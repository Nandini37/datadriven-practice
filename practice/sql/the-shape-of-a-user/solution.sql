SELECT
    user_id,
    COUNT_IF(event_type = 'search') AS searches,
    COUNT_IF(event_type = 'add_to_cart') AS add_to_carts,
    COUNT_IF(event_type = 'purchase') AS purchases
FROM event_data
GROUP BY user_id
ORDER BY user_id NULLS FIRST;
