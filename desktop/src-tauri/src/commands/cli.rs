use std::path::{Path, PathBuf};
use std::process::Command;

use crate::models::{CliCommandRequest, CliCommandResult, DoctorResult};
use crate::project::resolve_project_dir;

const ALLOWED_COMMANDS: &[&str] = &[
    "init",
    "ingest",
    "mailboxes",
    "list",
    "recommend",
    "status",
    "daily",
    "doctor",
    "summarize",
    "index",
    "review",
    "ask",
    "ask-date",
    "compare",
    "feedback",
    "feedback-status",
];

#[tauri::command]
pub fn run_doctor(project_dir: String, date: String) -> Result<DoctorResult, String> {
    let result = execute_cli_command(&project_dir, "doctor", &[String::from("--date"), date])?;
    Ok(DoctorResult {
        status: result.status,
        output: result.output,
    })
}

#[tauri::command]
pub fn run_cli_command(
    project_dir: String,
    request: CliCommandRequest,
) -> Result<CliCommandResult, String> {
    validate_cli_request(&request)?;
    execute_cli_command(&project_dir, &request.command, &request.args)
}

fn execute_cli_command(
    project_dir: &str,
    command_name: &str,
    args: &[String],
) -> Result<CliCommandResult, String> {
    let project_root = resolve_project_dir(project_dir)?;
    let python = python_executable(&project_root);
    let output = Command::new(&python)
        .current_dir(&project_root)
        .arg("-X")
        .arg("utf8")
        .arg("-m")
        .arg("paper_pilot.cli")
        .arg(command_name)
        .args(args)
        .output()
        .map_err(|err| format!("执行 CLI 失败: {err}"))?;

    let stdout = String::from_utf8_lossy(&output.stdout);
    let stderr = String::from_utf8_lossy(&output.stderr);
    let combined_output = match (stdout.trim().is_empty(), stderr.trim().is_empty()) {
        (false, false) => format!("{stdout}\n{stderr}"),
        (false, true) => stdout.to_string(),
        (true, false) => stderr.to_string(),
        (true, true) => String::from("CLI 未输出内容"),
    };
    let request = CliCommandRequest {
        command: command_name.to_string(),
        args: args.to_vec(),
    };

    Ok(CliCommandResult {
        status: parse_status(&combined_output, output.status.success()),
        command: command_display(&request),
        output: combined_output,
        success: output.status.success(),
    })
}

fn validate_cli_request(request: &CliCommandRequest) -> Result<(), String> {
    if !ALLOWED_COMMANDS.contains(&request.command.as_str()) {
        return Err(format!("不允许执行 CLI 命令: {}", request.command));
    }

    if request.args.len() > 64 {
        return Err(String::from("CLI 参数过多"));
    }

    for arg in &request.args {
        if arg.contains('\0') {
            return Err(String::from("CLI 参数包含非法字符"));
        }
        if arg.len() > 4_000 {
            return Err(String::from("CLI 参数过长"));
        }
    }

    if request.command == "review" && !request.args.iter().any(|arg| arg == "--yes") {
        return Err(String::from(
            "桌面端不执行交互式 review, 请使用 --yes 确认非交互执行",
        ));
    }

    Ok(())
}

fn command_display(request: &CliCommandRequest) -> String {
    let mut parts = vec![String::from("paper-pilot"), request.command.clone()];
    parts.extend(request.args.iter().map(|arg| quote_arg(arg)));
    parts.join(" ")
}

fn quote_arg(arg: &str) -> String {
    if arg.is_empty() || arg.chars().any(char::is_whitespace) {
        format!("\"{}\"", arg.replace('"', "\\\""))
    } else {
        arg.to_string()
    }
}

fn python_executable(project_root: &Path) -> PathBuf {
    let windows_venv = project_root.join(".venv").join("Scripts").join("python.exe");
    if windows_venv.exists() {
        return windows_venv;
    }

    let unix_venv = project_root.join(".venv").join("bin").join("python");
    if unix_venv.exists() {
        return unix_venv;
    }

    PathBuf::from("python")
}

fn parse_status(output: &str, success: bool) -> String {
    if output.contains("Status: OK") {
        String::from("OK")
    } else if output.contains("Status: WARN") {
        String::from("WARN")
    } else if output.contains("Status: ERROR") || !success {
        String::from("ERROR")
    } else {
        String::from("WARN")
    }
}

#[cfg(test)]
mod tests {
    use crate::models::CliCommandRequest;

    use super::{command_display, validate_cli_request};

    #[test]
    fn rejects_commands_outside_whitelist() {
        let request = CliCommandRequest {
            command: String::from("powershell"),
            args: vec![String::from("-Command"), String::from("Get-ChildItem")],
        };

        let result = validate_cli_request(&request);

        assert!(result.is_err());
    }

    #[test]
    fn allows_public_cli_commands_needed_by_desktop_shell() {
        let commands = [
            "init",
            "ingest",
            "mailboxes",
            "list",
            "recommend",
            "status",
            "daily",
            "doctor",
            "summarize",
            "index",
            "review",
            "ask",
            "ask-date",
            "compare",
            "feedback",
            "feedback-status",
        ];

        for command in commands {
            let args = if command == "review" {
                vec![String::from("--yes")]
            } else {
                Vec::new()
            };
            let request = CliCommandRequest {
                command: String::from(command),
                args,
            };

            let result = validate_cli_request(&request);

            assert!(result.is_ok(), "{command} should be allowed");
        }
    }

    #[test]
    fn rejects_interactive_review_commands() {
        let request = CliCommandRequest {
            command: String::from("review"),
            args: vec![String::from("--date"), String::from("2026-07-02")],
        };

        let result = validate_cli_request(&request);

        assert!(result.is_err());
    }

    #[test]
    fn formats_cli_command_without_shell_execution() {
        let request = CliCommandRequest {
            command: String::from("ask-date"),
            args: vec![
                String::from("--date"),
                String::from("2026-07-02"),
                String::from("question with spaces"),
            ],
        };

        let result = command_display(&request);

        assert_eq!(
            result,
            "paper-pilot ask-date --date 2026-07-02 \"question with spaces\""
        );
    }
}
