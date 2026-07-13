mod commands;
mod models;
mod project;

fn main() {
    tauri::Builder::default()
        .plugin(tauri_plugin_dialog::init())
        .invoke_handler(tauri::generate_handler![
            commands::project::load_day_snapshot,
            commands::project::validate_project_dir,
            commands::cli::run_doctor,
            commands::cli::run_cli_command
        ])
        .run(tauri::generate_context!())
        .expect("failed to run Paper Pilot desktop app");
}
