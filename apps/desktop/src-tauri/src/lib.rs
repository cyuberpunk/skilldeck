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
#[tauri::command]
fn engine(args: Vec<String>) -> Result<String, String> {
    let path = engine_path()?;
    let output = Command::new("python3")
        .arg(&path)
        .args(&args)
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

#[cfg_attr(mobile, tauri::mobile_entry_point)]
pub fn run() {
    tauri::Builder::default()
        .invoke_handler(tauri::generate_handler![engine])
        .run(tauri::generate_context!())
        .expect("error while running skilldeck desktop");
}

#[cfg(test)]
mod tests {
    #[test]
    fn engine_commands_return_json() {
        for args in [
            vec!["scan", "--json"],
            vec!["mcp", "list", "--json"],
            vec!["agents", "--json"],
            vec!["versions", "--json"],
            vec!["usage", "--json"],
        ] {
            let out = super::engine(args.iter().map(|a| a.to_string()).collect());
            match out {
                Ok(text) => assert!(!text.trim().is_empty(), "{args:?} returned empty"),
                Err(err) => panic!("{args:?} failed: {err}"),
            }
        }
    }
}

