use serde::{Deserialize, Serialize};

#[derive(Debug, Clone, Deserialize, Serialize)]
pub struct PaperItem {
    #[serde(default)]
    pub arxiv_id: String,
    #[serde(default)]
    pub title: String,
    #[serde(default)]
    pub authors: Vec<String>,
    #[serde(default, rename = "abstract")]
    pub abstract_text: String,
    #[serde(default)]
    pub arxiv_url: String,
    #[serde(default)]
    pub pdf_url: String,
    #[serde(default)]
    pub source_email_id: String,
    #[serde(default)]
    pub ingested_at: String,
}

#[derive(Debug, Clone, Deserialize, Serialize)]
pub struct RecommendationItem {
    #[serde(default)]
    pub rank: i64,
    #[serde(default)]
    pub arxiv_id: String,
    #[serde(default)]
    pub title: String,
    #[serde(default)]
    pub recommendation_level: String,
    #[serde(default)]
    pub reason: String,
    #[serde(default)]
    pub preference_rationale: Option<String>,
}

#[derive(Debug, Clone, Deserialize, Serialize)]
pub struct ReadingStateItem {
    #[serde(default)]
    pub arxiv_id: String,
    #[serde(default)]
    pub title: String,
    #[serde(default)]
    pub recommended: bool,
    #[serde(default)]
    pub selected: bool,
    #[serde(default)]
    pub summarized: bool,
    #[serde(default)]
    pub skipped: bool,
    #[serde(default)]
    pub feedback_added: bool,
    #[serde(default)]
    pub updated_at: String,
}

#[derive(Debug, Serialize)]
pub struct DaySnapshot {
    pub date: String,
    pub papers: Vec<PaperItem>,
    pub recommendations: Vec<RecommendationItem>,
    pub reading_state: Vec<ReadingStateItem>,
    pub report_markdown: String,
    pub summarized_ids: Vec<String>,
    pub indexed_ids: Vec<String>,
}

#[derive(Debug, Serialize)]
pub struct DoctorResult {
    pub status: String,
    pub output: String,
}

#[derive(Debug, Serialize)]
pub struct ProjectValidationResult {
    pub project_dir: String,
    pub valid: bool,
    pub missing: Vec<String>,
    pub message: String,
}

#[derive(Debug, Deserialize)]
pub struct CliCommandRequest {
    pub command: String,
    #[serde(default)]
    pub args: Vec<String>,
}

#[derive(Debug, Serialize)]
pub struct CliCommandResult {
    pub status: String,
    pub command: String,
    pub output: String,
    pub success: bool,
}
