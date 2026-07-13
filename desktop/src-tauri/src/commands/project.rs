use crate::models::{DaySnapshot, ProjectValidationResult};
use crate::project as project_reader;

#[tauri::command]
pub fn load_day_snapshot(project_dir: String, date: String) -> Result<DaySnapshot, String> {
    project_reader::load_day_snapshot(&project_dir, &date)
}

#[tauri::command]
pub fn validate_project_dir(project_dir: String) -> Result<ProjectValidationResult, String> {
    project_reader::validate_project_dir(&project_dir)
}
