SELECT
    LOWER(TRIM(u.username)) AS username,
    u.account_status,
    u.signup_date,
    s.session_start
FROM users u
LEFT JOIN user_sessions s
    ON u.user_id = s.user_id
ORDER BY
    username,
    s.session_start ASC NULLS FIRST;
