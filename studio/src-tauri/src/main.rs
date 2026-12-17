#![cfg_attr(not(debug_assertions), windows_subsystem = "windows")]

use serde_json::Value;
use std::{
    io::Write,
    process::{Command, Stdio},
};

const CORE: &[u8] = include_bytes!(concat!(env!("OUT_DIR"), "/core.zip"));

fn backend(request: Value) -> Result<Value, String> {
    let payload = serde_json::to_vec(&request).map_err(|e| e.to_string())?;
    if payload.len() > 256 * 1024 {
        return Err("La solicitud es demasiado grande.".into());
    }
    let python = if cfg!(windows) {
        "python.exe"
    } else {
        "python3"
    };
    let mut command = Command::new(python);
    #[cfg(windows)]
    {
        use std::os::windows::process::CommandExt;
        command.creation_flags(0x08000000);
    }
    let mut child = command
        .args(["-I", "-S", "-B", "-c", include_str!("../../bootstrap.py")])
        .current_dir(std::env::temp_dir())
        .stdin(Stdio::piped())
        .stdout(Stdio::piped())
        .stderr(Stdio::piped())
        .spawn()
        .map_err(|e| format!("Se necesita Python 3.11 o posterior. {e}"))?;
    let mut input = child.stdin.take().unwrap();
    let sent = input
        .write_all(&(CORE.len() as u32).to_le_bytes())
        .and_then(|_| input.write_all(CORE))
        .and_then(|_| input.write_all(&payload));
    drop(input);
    let output = child.wait_with_output().map_err(|e| e.to_string())?;
    if !output.status.success() || sent.is_err() {
        return Err("No se pudo iniciar Olympus Core. Comprueba Python 3.11 o posterior.".into());
    }
    let response: Value = serde_json::from_slice(&output.stdout)
        .map_err(|_| "Respuesta inválida de Olympus Core.")?;
    if let Some(message) = response["error"].as_str() {
        return Err(message.to_owned());
    }
    response
        .get("data")
        .cloned()
        .ok_or_else(|| "Faltan datos de Olympus Core.".into())
}

#[tauri::command]
async fn studio(request: Value) -> Result<Value, String> {
    tauri::async_runtime::spawn_blocking(move || backend(request))
        .await
        .map_err(|e| e.to_string())?
}

fn main() {
    tauri::Builder::default()
        .invoke_handler(tauri::generate_handler![studio])
        .run(tauri::generate_context!())
        .expect("Olympus Studio failed to start");
}

#[cfg(test)]
mod tests {
    use super::*;
    use serde_json::json;

    #[test]
    fn embedded_core_validates_a_complete_team_without_a_provider() {
        let mut team = json!({});
        for role in ["kael", "atlas", "kovan", "talos", "vera", "veyra"] {
            team[role] = json!({"model": "openai/gpt-6-luna", "effort": "low"});
        }
        let answer = backend(json!({"action": "validate", "team": team})).unwrap();
        assert_eq!(answer, json!([]));
        assert!(backend(json!({"action": "validate", "team": {}})).is_err());
        assert!(backend(json!({"action": "shell"})).is_err());
    }
}
