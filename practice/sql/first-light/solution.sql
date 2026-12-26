WITH first_success AS (
    SELECT
        repo_name,
        MIN(built_at) AS first_success_at
    FROM ci_builds
    WHERE status = 'success'
    GROUP BY repo_name
)
SELECT
    c.author,
    AVG(c.added) AS avg_lines_added,
    AVG(c.removed) AS avg_lines_removed
FROM repo_commits c
INNER JOIN first_success f
    ON c.repo_name = f.repo_name
WHERE c.commit_at < f.first_success_at
GROUP BY c.author
ORDER BY avg_lines_added DESC;
