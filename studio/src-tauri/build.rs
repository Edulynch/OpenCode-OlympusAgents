use std::{env, path::PathBuf, process::Command};

fn main() {
    let output = PathBuf::from(env::var_os("OUT_DIR").unwrap()).join("core.zip");
    let python = if cfg!(windows) { "python" } else { "python3" };
    println!("cargo:rerun-if-changed=../pack.py");
    let status = Command::new(python)
        .args(["-I", "-B", "../pack.py"])
        .arg(output)
        .status()
        .expect("Python 3.11+ is needed to package Olympus Core");
    assert!(status.success(), "Olympus Core packaging failed");
    tauri_build::build()
}
