use serde::{Deserialize, Serialize};
use std::fs;
use std::io::Write;
use std::path::{Path, PathBuf};
use std::process::{Command, Stdio};
use tauri::{AppHandle, Manager};

#[derive(Serialize, Deserialize)]
#[serde(rename_all = "camelCase")]
pub struct SetupStatus {
    pub uv_available: bool,
    pub browser_path: Option<String>,
    pub browser_ready: bool,
    pub cache_dir: String,
}

#[derive(Serialize, Deserialize, Debug)]
#[serde(rename_all = "camelCase")]
pub struct AutomationPayload {
    pub script: String,
    pub params: serde_json::Value,
    pub headless: bool,
    pub browser_path: Option<String>,
}

#[derive(Serialize, Deserialize)]
#[serde(rename_all = "camelCase")]
pub struct AutomationResult {
    pub ok: bool,
    pub result: serde_json::Value,
    pub error: Option<String>,
    pub execution_time_ms: f64,
}

pub fn detect_browser() -> Option<String> {
    let candidates = [
        "/usr/bin/google-chrome",
        "/usr/bin/chromium-browser",
        "/usr/bin/chromium",
        "/snap/bin/chromium",
        r"C:\Program Files\Google\Chrome\Application\chrome.exe",
        r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
        r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
    ];
    candidates
        .iter()
        .find(|p| std::path::Path::new(p).exists())
        .map(|p| p.to_string())
}

fn playwright_browser_root() -> Option<PathBuf> {
    if let Some(path) = std::env::var_os("PLAYWRIGHT_BROWSERS_PATH") {
        if path != "0" {
            return Some(PathBuf::from(path));
        }
    }

    #[cfg(target_os = "windows")]
    {
        std::env::var_os("LOCALAPPDATA")
            .map(PathBuf::from)
            .map(|path| path.join("ms-playwright"))
    }

    #[cfg(target_os = "macos")]
    {
        std::env::var_os("HOME").map(|home| {
            PathBuf::from(home)
                .join("Library")
                .join("Caches")
                .join("ms-playwright")
        })
    }

    #[cfg(not(any(target_os = "windows", target_os = "macos")))]
    {
        std::env::var_os("HOME")
            .map(PathBuf::from)
            .map(|path| path.join(".cache").join("ms-playwright"))
    }
}

fn playwright_chromium_executable(root: &Path) -> Option<PathBuf> {
    let entries = fs::read_dir(root).ok()?;

    for entry in entries.flatten() {
        let path = entry.path();
        let Some(name) = path.file_name().and_then(|name| name.to_str()) else {
            continue;
        };

        if !name.starts_with("chromium-") {
            continue;
        }

        let candidates = if cfg!(target_os = "windows") {
            vec![path.join("chrome-win").join("chrome.exe")]
        } else if cfg!(target_os = "macos") {
            vec![path
                .join("chrome-mac")
                .join("Chromium.app")
                .join("Contents")
                .join("MacOS")
                .join("Chromium")]
        } else {
            vec![
                path.join("chrome-linux64").join("chrome"),
                path.join("chrome-linux").join("chrome"),
            ]
        };

        for executable in candidates {
            if executable.exists() {
                return Some(executable);
            }
        }
    }

    None
}

fn playwright_chromium_available() -> bool {
    playwright_browser_root()
        .as_deref()
        .and_then(playwright_chromium_executable)
        .is_some()
}

fn format_command_output(output: &std::process::Output) -> String {
    let status = output
        .status
        .code()
        .map(|code| code.to_string())
        .unwrap_or_else(|| "terminated by signal".to_string());
    let stdout = String::from_utf8_lossy(&output.stdout);
    let stderr = String::from_utf8_lossy(&output.stderr);

    format!(
        "exit status: {}\nstdout:\n{}\nstderr:\n{}",
        status,
        stdout.trim(),
        stderr.trim()
    )
}

fn project_root() -> PathBuf {
    PathBuf::from(env!("CARGO_MANIFEST_DIR"))
        .parent()
        .unwrap_or_else(|| Path::new("."))
        .to_path_buf()
}

#[tauri::command]
pub fn check_setup(app: AppHandle) -> SetupStatus {
    let uv_available = Command::new("uv")
        .arg("--version")
        .stdout(Stdio::null())
        .stderr(Stdio::null())
        .status()
        .map(|s| s.success())
        .unwrap_or(false);

    let browser_path = detect_browser();
    let browser_ready = browser_path.is_some() || playwright_chromium_available();
    let cache_dir = app
        .path()
        .app_cache_dir()
        .unwrap_or_default()
        .to_string_lossy()
        .to_string();

    SetupStatus {
        uv_available,
        browser_path,
        browser_ready,
        cache_dir,
    }
}

#[tauri::command]
pub async fn run_automation(
    app: AppHandle,
    payload: AutomationPayload,
) -> Result<AutomationResult, String> {
    let runner_path = if cfg!(debug_assertions) {
        project_root().join("sidecar").join("runner.py")
    } else {
        app.path()
            .resource_dir()
            .unwrap_or_default()
            .join("sidecar")
            .join("runner.py")
    };

    let mut command = Command::new("uv");
    command.args(["run", "--with", "playwright", "python"]);

    if cfg!(debug_assertions) {
        command.current_dir(project_root());
    }

    let mut child = command
        .arg(runner_path)
        .stdin(Stdio::piped())
        .stdout(Stdio::piped())
        .stderr(Stdio::piped())
        .spawn()
        .map_err(|e| format!("Failed to spawn sidecar: {}", e))?;

    let mut stdin = child.stdin.take().ok_or("Failed to open stdin")?;
    let payload_json = serde_json::to_string(&payload).map_err(|e| e.to_string())?;
    stdin
        .write_all(payload_json.as_bytes())
        .map_err(|e| e.to_string())?;
    drop(stdin);

    let output = child.wait_with_output().map_err(|e| e.to_string())?;
    let stdout = String::from_utf8_lossy(&output.stdout);

    if !output.status.success() {
        return Err(format!(
            "Sidecar exited before returning a result.\n{}",
            format_command_output(&output)
        ));
    }

    serde_json::from_str(&stdout)
        .map_err(|e| format!("Failed to parse sidecar output: {}. Raw: {}", e, stdout))
}

#[tauri::command]
pub async fn start_setup(_app: AppHandle) -> Result<(), String> {
    let uv_available = Command::new("uv")
        .arg("--version")
        .stdout(Stdio::null())
        .stderr(Stdio::null())
        .status()
        .map(|s| s.success())
        .unwrap_or(false);

    if !uv_available {
        return Err("uv binary not found in PATH. Please install uv first.".to_string());
    }

    let output = Command::new("uv")
        .args([
            "run",
            "--with",
            "playwright",
            "python",
            "-c",
            "import playwright",
        ])
        .output()
        .map_err(|e| format!("Failed to prepare Python Playwright package: {}", e))?;

    if !output.status.success() {
        return Err(format!(
            "Failed to prepare Python Playwright package.\n{}",
            format_command_output(&output)
        ));
    }

    if detect_browser().is_none() && !playwright_chromium_available() {
        let output = Command::new("uv")
            .args([
                "run",
                "--with",
                "playwright",
                "playwright",
                "install",
                "chromium",
            ])
            .output()
            .map_err(|e| format!("Failed to start browser installer: {}", e))?;

        if !output.status.success() {
            return Err(format!(
                "Failed to install Playwright Chromium.\n{}",
                format_command_output(&output)
            ));
        }

        if !playwright_chromium_available() {
            return Err(
                "Playwright finished, but Chromium was not found in the browser cache.".to_string(),
            );
        }
    }

    Ok(())
}
