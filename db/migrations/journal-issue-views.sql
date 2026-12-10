CREATE TABLE IF NOT EXISTS journal_issue_views (
    month date NOT NULL,
    issue_slug text NOT NULL,
    views bigint NOT NULL CHECK (views > 0),
    PRIMARY KEY (month, issue_slug)
);
