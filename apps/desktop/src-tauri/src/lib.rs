use std::path::PathBuf;
use std::process::Command;

/// Where the Python engine lives. The env var wins, then the engine in this
/// repo (dev), then the copy Homebrew puts in the home folder.
fn engine_path() -> Result<PathBuf, String> {
    if let Ok(value) = std::env::var("SKILLDECK_ENGINE") {
        if !value.is_empty() {
            return Ok(PathBuf::from(value));
        }
    }
    let dev = PathBuf::from(env!("CARGO_MANIFEST_DIR"))
        .join("../../../packages/engine/skill_manager.py");
    if dev.is_file() {
        return Ok(dev.canonicalize().unwrap_or(dev));
    }
    if let Ok(home) = std::env::var("HOME") {
        let installed = PathBuf::from(home)
            .join(".agents/library/skills/skill-manager-engine/skill_manager.py");
        if installed.is_file() {
            return Ok(installed);
        }
    }
    Err("engine not found: set SKILLDECK_ENGINE".to_string())
}

/// One call into the engine. The engine is the only writer, so the UI never
/// touches symlinks or state files itself.
/// Interpreter the engine can actually run on. The engine uses 3.10 syntax,
/// and a stock macOS python3 is 3.9, so a bare "python3" is not enough.
fn python_path() -> Result<String, String> {
    use std::sync::OnceLock;
    static FOUND: OnceLock<Result<String, String>> = OnceLock::new();
    FOUND
        .get_or_init(|| {
            if let Ok(value) = std::env::var("SKILLDECK_PYTHON") {
                if !value.is_empty() {
                    return Ok(value);
                }
            }
            // A launchd started app has a minimal PATH, so the versioned names
            // and the usual install locations are both probed.
            let mut candidates: Vec<String> = ["python3.14", "python3.13", "python3.12", "python3.11", "python3.10", "python3"]
                .iter()
                .map(|name| name.to_string())
                .collect();
            if let Ok(home) = std::env::var("HOME") {
                for prefix in [
                    "/opt/homebrew/bin",
                    "/usr/local/bin",
                    "/usr/bin",
                ] {
                    for name in ["python3", "python3.13", "python3.12", "python3.11"] {
                        candidates.push(format!("{prefix}/{name}"));
                    }
                }
                for suffix in [
                    ".local/share/mise/shims/python3",
                    ".asdf/shims/python3",
                    ".pyenv/shims/python3",
                    ".local/bin/python3",
                ] {
                    candidates.push(format!("{home}/{suffix}"));
                }
            }
            for candidate in candidates {
                let probe = Command::new(&candidate)
                    .args(["-c", "import sys; raise SystemExit(0 if sys.version_info >= (3, 10) else 1)"])
                    .status();
                if matches!(probe, Ok(status) if status.success()) {
                    return Ok(candidate);
                }
            }
            Err("python 3.10 or newer is required; set SKILLDECK_PYTHON to it".to_string())
        })
        .clone()
}

fn run_engine(args: &[String], home: Option<&str>) -> Result<String, String> {
    let path = engine_path()?;
    let mut command = Command::new(python_path()?);
    command.arg(&path).args(args);
    if let Some(home) = home {
        command.env("HOME", home);
    }
    let output = command
        .output()
        .map_err(|err| format!("could not run engine: {err}"))?;
    if !output.status.success() {
        let stderr = String::from_utf8_lossy(&output.stderr);
        return Err(if stderr.trim().is_empty() {
            format!("engine exited with {}", output.status)
        } else {
            stderr.trim().to_string()
        });
    }
    Ok(String::from_utf8_lossy(&output.stdout).to_string())
}

/// One call into the engine on the real home.
#[tauri::command]
fn engine(args: Vec<String>) -> Result<String, String> {
    run_engine(&args, None)
}

/// Open a path in the desktop default handler. Only existing paths are opened,
/// so a stale config path reports instead of launching Finder on nothing.
#[tauri::command]
fn open_path(path: String) -> Result<(), String> {
    let target = PathBuf::from(&path);
    if !target.exists() {
        return Err(format!("no such path: {path}"));
    }
    Command::new("open")
        .arg(&target)
        .status()
        .map_err(|err| format!("could not open {path}: {err}"))?;
    Ok(())
}

/// Put one string on the system clipboard through pbcopy, so no Tauri plugin
/// and no WebView clipboard permission is involved.
#[tauri::command]
fn copy_path(text: String) -> Result<(), String> {
    use std::io::Write;
    use std::process::Stdio;
    let mut child = Command::new("pbcopy")
        .stdin(Stdio::piped())
        .spawn()
        .map_err(|err| format!("could not start pbcopy: {err}"))?;
    child
        .stdin
        .as_mut()
        .ok_or_else(|| "pbcopy stdin unavailable".to_string())?
        .write_all(text.as_bytes())
        .map_err(|err| format!("could not write to pbcopy: {err}"))?;
    let status = child.wait().map_err(|err| format!("pbcopy failed: {err}"))?;
    if !status.success() {
        return Err(format!("pbcopy exited with {status}"));
    }
    Ok(())
}

/// Write an export next to the user's other downloads and return the path.
/// The name is a plain file name: separators and parent steps are refused so
/// the UI can never write outside the download folder.
#[tauri::command]
fn save_text(name: String, text: String) -> Result<String, String> {
    if name.is_empty() || name.contains('/') || name.contains('\\') || name.contains("..") {
        return Err(format!("bad export name: {name}"));
    }
    let home = std::env::var("HOME").map_err(|_| "HOME is not set".to_string())?;
    let dir = PathBuf::from(home).join("Downloads");
    std::fs::create_dir_all(&dir).map_err(|err| format!("could not create {dir:?}: {err}"))?;
    let target = dir.join(&name);
    std::fs::write(&target, text).map_err(|err| format!("could not write {target:?}: {err}"))?;
    Ok(target.to_string_lossy().to_string())
}

/// Turn an osascript choose folder result into a path, or None when the user
/// cancelled. Kept separate from the call so both branches are testable.
fn parse_choose_folder(stdout: &str, stderr: &str) -> Result<Option<String>, String> {
    let trimmed = stdout.trim();
    if !trimmed.is_empty() {
        let path = trimmed.trim_end_matches('/').to_string();
        return Ok(Some(path));
    }
    if stderr.contains("User canceled") || stderr.contains("-128") {
        return Ok(None);
    }
    Err(format!("folder picker failed: {}", stderr.trim()))
}

/// Native folder picker through osascript, so no Tauri plugin and no webview
/// permission is involved.
#[tauri::command]
fn pick_folder() -> Result<Option<String>, String> {
    let output = Command::new("osascript")
        .args(["-e", "POSIX path of (choose folder with prompt \"Add a repository\")"])
        .output()
        .map_err(|err| format!("could not start osascript: {err}"))?;
    parse_choose_folder(
        &String::from_utf8_lossy(&output.stdout),
        &String::from_utf8_lossy(&output.stderr),
    )
}

#[cfg_attr(mobile, tauri::mobile_entry_point)]
pub fn run() {
    tauri::Builder::default()
        .invoke_handler(tauri::generate_handler![engine, open_path, copy_path, save_text, pick_folder])
        .run(tauri::generate_context!())
        .expect("error while running skilldeck desktop");
}

#[cfg(test)]
mod tests {
    use std::ffi::OsString;
    use std::path::{Path, PathBuf};
    use std::sync::{Mutex, MutexGuard};

    // Process env is global and tests run in parallel, so every test that reads
    // or writes HOME or SKILLDECK_ENGINE holds this lock.
    static ENV_LOCK: Mutex<()> = Mutex::new(());

    fn env_lock() -> MutexGuard<'static, ()> {
        ENV_LOCK
            .lock()
            .unwrap_or_else(|poisoned| poisoned.into_inner())
    }

    // Puts the previous value back on drop, so a failed assert cannot leak the
    // change into another test.
    struct EnvVar {
        key: &'static str,
        previous: Option<OsString>,
    }

    impl EnvVar {
        fn set(key: &'static str, value: Option<&str>) -> Self {
            let previous = std::env::var_os(key);
            match value {
                Some(value) => std::env::set_var(key, value),
                None => std::env::remove_var(key),
            }
            Self { key, previous }
        }
    }

    impl Drop for EnvVar {
        fn drop(&mut self) {
            match self.previous.take() {
                Some(value) => std::env::set_var(self.key, &value),
                None => std::env::remove_var(self.key),
            }
        }
    }

    fn temp_dir(label: &str) -> PathBuf {
        let dir = std::env::temp_dir().join(format!(
            "skilldeck-rust-test-{}-{label}",
            std::process::id()
        ));
        std::fs::create_dir_all(&dir).expect("temp dir");
        dir
    }

    fn utf8(path: &Path) -> &str {
        path.to_str().expect("utf8 path")
    }

    #[test]
    fn engine_path_prefers_the_env_var_then_the_repo_copy() {
        let _lock = env_lock();
        let home = temp_dir("engine-path-home");
        let _home = EnvVar::set("HOME", Some(utf8(&home)));

        let override_file = temp_dir("engine-path-override").join("engine.py");
        std::fs::write(&override_file, "").expect("write override");
        {
            let _engine = EnvVar::set("SKILLDECK_ENGINE", Some(utf8(&override_file)));
            assert_eq!(
                super::engine_path().expect("engine from SKILLDECK_ENGINE"),
                override_file
            );
        }

        let dev = Path::new(env!("CARGO_MANIFEST_DIR"))
            .join("../../../packages/engine/skill_manager.py");
        assert!(dev.is_file(), "repo engine missing: {dev:?}");
        let expected = dev.canonicalize().expect("canonical repo engine");
        {
            let _engine = EnvVar::set("SKILLDECK_ENGINE", None);
            assert_eq!(
                super::engine_path().expect("engine from the repo copy"),
                expected
            );
        }
    }

    #[test]
    fn engine_commands_return_json() {
        // engine_path reads SKILLDECK_ENGINE, so this waits out the env tests.
        let _lock = env_lock();
        for args in [
            vec!["scan", "--json"],
            vec!["mcp", "list", "--json"],
            vec!["agents", "--json"],
            vec!["versions", "--json"],
            vec!["usage", "--json"],
        ] {
            let home = std::env::temp_dir().join("skilldeck-rust-test-home");
            std::fs::create_dir_all(&home).expect("temp home");
            let home = home.to_str().expect("utf8 home").to_string();
            let args: Vec<String> = args.iter().map(|a| a.to_string()).collect();
            let out = super::run_engine(&args, Some(&home));
            match out {
                Ok(text) => assert!(!text.trim().is_empty(), "{args:?} returned empty"),
                Err(err) => panic!("{args:?} failed: {err}"),
            }
        }
    }

    #[test]
    fn run_engine_passes_args_and_home_through() {
        let home = temp_dir("scan-json-home");
        let args = vec!["scan".to_string(), "--json".to_string()];
        let out = super::run_engine(&args, Some(utf8(&home))).expect("scan --json");
        let trimmed = out.trim();
        assert!(
            trimmed.starts_with('[') && trimmed.ends_with(']'),
            "scan --json is not a JSON array: {trimmed}"
        );
        assert_eq!(trimmed, "[]", "--json on an empty temp home");
    }

    #[test]
    fn run_engine_returns_stderr_when_the_engine_fails() {
        let home = temp_dir("scan-fail-home");
        let args = vec!["scan".to_string(), "--bogus-flag".to_string()];
        let err = super::run_engine(&args, Some(utf8(&home)))
            .expect_err("a bogus flag must fail the engine call");
        assert!(
            err.contains("unrecognized arguments: --bogus-flag"),
            "stderr text missing from the error: {err}"
        );
    }

    #[test]
    fn save_text_rejects_paths_that_escape_the_download_folder() {
        for name in ["../etc/passwd", "a/b.csv", "", ".."] {
            let err = super::save_text(name.to_string(), "x".to_string()).unwrap_err();
            assert!(err.contains("bad export name"), "{name}: {err}");
        }
    }

    #[test]
    fn save_text_writes_the_file_into_downloads() {
        let _lock = env_lock();
        let home = temp_dir("save-text-home");
        let _home = EnvVar::set("HOME", Some(utf8(&home)));

        let content = "name,count\nalpha,2\n";
        let returned =
            super::save_text("report.csv".to_string(), content.to_string()).expect("save_text");
        let expected = home.join("Downloads").join("report.csv");
        assert_eq!(returned, expected.to_string_lossy());
        assert_eq!(
            std::fs::read_to_string(&expected).expect("read saved file"),
            content
        );
    }

    #[test]
    fn parse_choose_folder_handles_path_and_cancel() {
        assert_eq!(
            super::parse_choose_folder("/Users/me/repo/\n", "").unwrap(),
            Some("/Users/me/repo".to_string())
        );
        assert_eq!(
            super::parse_choose_folder("", "execution error: User canceled. (-128)").unwrap(),
            None
        );
        assert!(super::parse_choose_folder("", "boom").is_err());
    }

    #[test]
    fn python_path_finds_a_supported_interpreter() {
        let found = super::python_path().expect("a python 3.10+ interpreter");
        assert!(!found.is_empty(), "empty interpreter name");
    }

    #[test]
    fn open_path_rejects_a_missing_path() {
        let err = super::open_path("/definitely/not/here".to_string()).unwrap_err();
        assert!(err.contains("no such path"), "{err}");
    }
}

