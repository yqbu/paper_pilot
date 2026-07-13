use std::fs;
use std::path::{Path, PathBuf};

use serde::de::DeserializeOwned;
use serde_json::Value;

use crate::models::{
    DaySnapshot, PaperItem, ProjectValidationResult, ReadingStateItem, RecommendationItem,
};

pub fn load_day_snapshot(project_dir: &str, date: &str) -> Result<DaySnapshot, String> {
    let project_root = resolve_project_dir(project_dir)?;
    let data_dir = project_root.join("data");

    let papers = read_items_file::<PaperItem>(&data_dir.join("papers").join("by_date").join(format!("{date}.json")))?;
    let recommendations = read_items_file::<RecommendationItem>(&data_dir.join("recommendations").join(format!("{date}.json")))?;
    let reading_state = read_items_file::<ReadingStateItem>(&data_dir.join("reading_state").join(format!("{date}.json")))?;
    let report_markdown = read_optional_text(&data_dir.join("reports").join(format!("{date}.md")))?;
    let summarized_ids = scan_stems(&data_dir.join("summaries"), "md")?;
    let indexed_ids = scan_stems(&data_dir.join("search_index"), "json")?;

    Ok(DaySnapshot {
        date: date.to_string(),
        papers,
        recommendations,
        reading_state,
        report_markdown,
        summarized_ids,
        indexed_ids,
    })
}

pub fn resolve_project_dir(project_dir: &str) -> Result<PathBuf, String> {
    let trimmed = project_dir.trim();
    let candidate = if trimmed.is_empty() {
        std::env::current_dir().map_err(|err| format!("无法读取当前目录: {err}"))?
    } else {
        PathBuf::from(trimmed)
    };

    let absolute = if candidate.is_absolute() {
        candidate
    } else {
        std::env::current_dir()
            .map_err(|err| format!("无法读取当前目录: {err}"))?
            .join(candidate)
    };

    if trimmed.is_empty() {
        if let Some(root) = find_project_root(&absolute) {
            return Ok(root);
        }
    }

    if !absolute.exists() {
        return Err(format!("项目目录不存在: {}", absolute.display()));
    }

    Ok(absolute)
}

pub fn validate_project_dir(project_dir: &str) -> Result<ProjectValidationResult, String> {
    let project_root = resolve_project_dir(project_dir)?;
    let checks = [
        ("pyproject.toml", project_root.join("pyproject.toml")),
        ("config.yaml", project_root.join("config.yaml")),
        ("src/paper_pilot", project_root.join("src").join("paper_pilot")),
        ("data", project_root.join("data")),
    ];

    let missing = checks
        .into_iter()
        .filter_map(|(label, path)| (!path.exists()).then(|| label.to_string()))
        .collect::<Vec<_>>();
    let valid = missing.is_empty();
    let message = if valid {
        String::from("项目目录可用")
    } else {
        format!("项目目录缺少: {}", missing.join(", "))
    };

    Ok(ProjectValidationResult {
        project_dir: project_root.display().to_string(),
        valid,
        missing,
        message,
    })
}

fn find_project_root(start: &Path) -> Option<PathBuf> {
    start.ancestors().find_map(|path| {
        let has_pyproject = path.join("pyproject.toml").exists();
        let has_package = path.join("src").join("paper_pilot").exists();
        if has_pyproject && has_package {
            Some(path.to_path_buf())
        } else {
            None
        }
    })
}

fn read_items_file<T>(path: &Path) -> Result<Vec<T>, String>
where
    T: DeserializeOwned,
{
    if !path.exists() {
        return Ok(Vec::new());
    }

    let text = fs::read_to_string(path)
        .map_err(|err| format!("读取文件失败 {}: {err}", path.display()))?;
    let value: Value = serde_json::from_str(&text)
        .map_err(|err| format!("解析 JSON 失败 {}: {err}", path.display()))?;

    if let Some(items) = value.get("items") {
        serde_json::from_value(items.clone())
            .map_err(|err| format!("解析 items 失败 {}: {err}", path.display()))
    } else {
        serde_json::from_value(value)
            .map_err(|err| format!("解析列表失败 {}: {err}", path.display()))
    }
}

fn read_optional_text(path: &Path) -> Result<String, String> {
    if !path.exists() {
        return Ok(String::new());
    }

    fs::read_to_string(path)
        .map_err(|err| format!("读取文件失败 {}: {err}", path.display()))
}

fn scan_stems(path: &Path, extension: &str) -> Result<Vec<String>, String> {
    if !path.exists() {
        return Ok(Vec::new());
    }

    let mut ids = Vec::new();
    for entry in fs::read_dir(path)
        .map_err(|err| format!("读取目录失败 {}: {err}", path.display()))?
    {
        let entry = entry.map_err(|err| format!("读取目录项失败 {}: {err}", path.display()))?;
        let entry_path = entry.path();
        let is_expected_extension = entry_path
            .extension()
            .and_then(|value| value.to_str())
            .is_some_and(|value| value.eq_ignore_ascii_case(extension));

        if is_expected_extension {
            if let Some(stem) = entry_path.file_stem().and_then(|value| value.to_str()) {
                ids.push(stem.to_string());
            }
        }
    }

    ids.sort();
    Ok(ids)
}
