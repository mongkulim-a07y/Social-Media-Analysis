-- Social Media Data Analysis (MySQL)
-- DQL: analysis queries 1-19
-- Prepared by: Kna Seva (queries 1-5), Vorn Leam (queries 6-10)
-- Run after 2_View_Procedure_Function_Trigger.sql and before 4_DML.sql.

-- NOTE: this version has 146 more comments than the report, so queries 2, 5 and 10
-- give slightly different results. The report's original SQL files are in Git, in commit c7bfd8b.

USE social_media;

-- ---------- Queries 1-5 (Kna Seva) ----------

-- ------------------------------------------------------------
-- Query 1: Users with the most posts
-- ------------------------------------------------------------
SELECT u.user_id,
       u.username,
       COUNT(p.post_id) AS total_posts
FROM users u
LEFT JOIN posts p ON u.user_id = p.user_id
GROUP BY u.user_id, u.username
ORDER BY total_posts DESC, u.username
LIMIT 5;  -- top 5: three users are tied at 11 posts, and all three are shown

-- ------------------------------------------------------------
-- Query 2: Top 10 posts with the most engagement
-- Engagement = likes + comments + shares.
-- ------------------------------------------------------------
SELECT p.post_id,
       u.username      AS author,
       p.post_type,
       p.content,
       COALESCE(l.total_likes, 0)    AS likes,
       COALESCE(c.total_comments, 0) AS comments,
       COALESCE(s.total_shares, 0)   AS shares,
       COALESCE(l.total_likes, 0)
         + COALESCE(c.total_comments, 0)
         + COALESCE(s.total_shares, 0) AS total_engagement
FROM posts p
JOIN users u ON p.user_id = u.user_id
LEFT JOIN (SELECT post_id, COUNT(*) AS total_likes
           FROM likes GROUP BY post_id) l ON p.post_id = l.post_id
LEFT JOIN (SELECT post_id, COUNT(*) AS total_comments
           FROM comments GROUP BY post_id) c ON p.post_id = c.post_id
LEFT JOIN (SELECT post_id, COUNT(*) AS total_shares
           FROM shares GROUP BY post_id) s ON p.post_id = s.post_id
ORDER BY total_engagement DESC, p.post_id
LIMIT 10;

-- ------------------------------------------------------------
-- Query 3: Most popular hashtags
-- ------------------------------------------------------------
SELECT h.hashtag_id,
       h.tag_name,
       COUNT(ph.post_id) AS times_used
FROM hashtags h
LEFT JOIN post_hashtags ph ON h.hashtag_id = ph.hashtag_id
GROUP BY h.hashtag_id, h.tag_name
ORDER BY times_used DESC, h.tag_name
LIMIT 5;

-- ------------------------------------------------------------
-- Query 4: Busiest day and hour for posting
-- 4a. Busiest day of the week
-- ------------------------------------------------------------
SELECT DAYNAME(created_at) AS day_of_week,
       COUNT(*)            AS total_posts
FROM posts
GROUP BY DAYNAME(created_at), DAYOFWEEK(created_at)
ORDER BY total_posts DESC;

-- 4b. Busiest hour of the day (24-hour clock)
SELECT HOUR(created_at) AS hour_of_day,
       COUNT(*)         AS total_posts
FROM posts
GROUP BY HOUR(created_at)
ORDER BY total_posts DESC, hour_of_day;

-- 4c. Busiest day + hour combined (top 5 time slots)
SELECT DAYNAME(created_at) AS day_of_week,
       HOUR(created_at)    AS hour_of_day,
       COUNT(*)            AS total_posts
FROM posts
GROUP BY DAYNAME(created_at), HOUR(created_at)
ORDER BY total_posts DESC, day_of_week, hour_of_day
LIMIT 5;

-- ------------------------------------------------------------
-- Query 5: Average engagement for each post type (text, photo, video)
-- ------------------------------------------------------------
SELECT t.post_type,
       COUNT(*)                         AS total_posts,
       ROUND(AVG(t.engagement), 2)      AS avg_engagement
FROM (
    SELECT p.post_id,
           p.post_type,
           (SELECT COUNT(*) FROM likes    WHERE post_id = p.post_id)
         + (SELECT COUNT(*) FROM comments WHERE post_id = p.post_id)
         + (SELECT COUNT(*) FROM shares   WHERE post_id = p.post_id) AS engagement
    FROM posts p
) AS t
GROUP BY t.post_type
ORDER BY avg_engagement DESC;

-- ---------- Queries 6-10 (Vorn Leam) ----------

-- 6. Users with the most followers
-- follows.followee_id = the user being followed
SELECT u.user_id,
       u.username,
       COUNT(f.follower_id) AS follower_count
FROM users u
LEFT JOIN follows f ON u.user_id = f.followee_id
GROUP BY u.user_id, u.username
ORDER BY follower_count DESC, u.username
LIMIT 10;


-- 7. Users who never posted
SELECT u.user_id,
       u.username,
       u.country,
       u.created_at
FROM users u
LEFT JOIN posts p ON u.user_id = p.user_id
WHERE p.post_id IS NULL
ORDER BY u.user_id;


-- 8. New users per month
SELECT DATE_FORMAT(created_at, '%Y-%m') AS signup_month,
       COUNT(*) AS new_users
FROM users
GROUP BY DATE_FORMAT(created_at, '%Y-%m')
ORDER BY signup_month;


-- 9. Number of users and posts for each country
-- COUNT(DISTINCT user_id) avoids counting a user once per post
SELECT u.country,
       COUNT(DISTINCT u.user_id) AS total_users,
       COUNT(p.post_id)          AS total_posts
FROM users u
LEFT JOIN posts p ON u.user_id = p.user_id
GROUP BY u.country
ORDER BY total_users DESC, total_posts DESC;


-- 10. Posts with more engagement than the average post
-- Engagement = likes + comments + shares
-- Each count is a separate subquery so the tables don't multiply each other's rows
SELECT pe.post_id,
       u.username,
       pe.content,
       pe.like_count,
       pe.comment_count,
       pe.share_count,
       pe.like_count + pe.comment_count + pe.share_count AS total_engagement
FROM (
    SELECT p.post_id,
           p.user_id,
           p.content,
           (SELECT COUNT(*) FROM likes    l WHERE l.post_id = p.post_id) AS like_count,
           (SELECT COUNT(*) FROM comments c WHERE c.post_id = p.post_id) AS comment_count,
           (SELECT COUNT(*) FROM shares   s WHERE s.post_id = p.post_id) AS share_count
    FROM posts p
) AS pe
JOIN users u ON pe.user_id = u.user_id
WHERE pe.like_count + pe.comment_count + pe.share_count >
      ( (SELECT COUNT(*) FROM likes)
      + (SELECT COUNT(*) FROM comments)
      + (SELECT COUNT(*) FROM shares) )
      / (SELECT COUNT(*) FROM posts)
ORDER BY total_engagement DESC, pe.post_id  -- post_id keeps tied posts in the same order
LIMIT 5;  -- top 5 of the 191 posts above the average of 9.62

-- ---------- Queries 11-19 (future work) ----------

-- ------------------------------------------------------------
-- Query 11: Top 10 posts with the most views
-- total_views counts every view, unique_viewers counts each user once
-- ------------------------------------------------------------
SELECT p.post_id,
       u.username                AS author,
       p.post_type,
       p.content,
       COUNT(*)                  AS total_views,
       COUNT(DISTINCT v.user_id) AS unique_viewers
FROM post_views v
JOIN posts p ON v.post_id = p.post_id
JOIN users u ON p.user_id = u.user_id
GROUP BY p.post_id, u.username, p.post_type, p.content
ORDER BY total_views DESC, p.post_id
LIMIT 10;

-- ------------------------------------------------------------
-- Query 12: Top 10 posts with the highest engagement rate
-- Engagement rate = engagement / views * 100
-- NULLIF gives NULL instead of dividing by 0 when a post has no views
-- ------------------------------------------------------------
SELECT post_id,
       content,
       GetEngagement(post_id) AS engagement,
       GetViews(post_id)      AS views,
       ROUND(100 * GetEngagement(post_id) / NULLIF(GetViews(post_id), 0), 1) AS engagement_rate
FROM posts
ORDER BY engagement_rate DESC, post_id
LIMIT 10;

-- ------------------------------------------------------------
-- Query 13: Average engagement rate for each post type
-- ------------------------------------------------------------
SELECT post_type,
       COUNT(*)                   AS total_posts,
       ROUND(AVG(GetViews(post_id)), 1) AS avg_views,
       ROUND(AVG(100 * GetEngagement(post_id) / NULLIF(GetViews(post_id), 0)), 1) AS avg_engagement_rate
FROM posts
GROUP BY post_type
ORDER BY avg_engagement_rate DESC;

-- ------------------------------------------------------------
-- Query 14: Where views come from
-- ------------------------------------------------------------
SELECT source,
       COUNT(*) AS total_views,
       ROUND(100 * COUNT(*) / (SELECT COUNT(*) FROM post_views), 1) AS percent
FROM post_views
GROUP BY source
ORDER BY total_views DESC;

-- ------------------------------------------------------------
-- Query 15: Top 10 most negative posts, with the reasons
-- ------------------------------------------------------------
SELECT ps.post_id,
       p.post_type,
       p.content,
       ps.positive,
       ps.negative,
       ps.neutral,
       ps.negative_percent,
       (SELECT GROUP_CONCAT(DISTINCT s.reason ORDER BY s.reason SEPARATOR ', ')
        FROM comments c
        JOIN comment_sentiment s ON c.comment_id = s.comment_id
        WHERE c.post_id = ps.post_id AND s.sentiment = 'negative') AS reasons
FROM post_sentiment ps
JOIN posts p ON ps.post_id = p.post_id
WHERE ps.negative > 0
ORDER BY ps.negative DESC, ps.negative_percent DESC, ps.post_id
LIMIT 10;

-- ------------------------------------------------------------
-- Query 16: Most common reasons for negative comments
-- ------------------------------------------------------------
SELECT reason,
       COUNT(*) AS total_comments
FROM comment_sentiment
WHERE sentiment = 'negative'
GROUP BY reason
ORDER BY total_comments DESC, reason;

-- ------------------------------------------------------------
-- Query 17: What makes a post negative?
-- Negative post = more negative than positive comments. Mixed = the same number.
-- ------------------------------------------------------------
SELECT t.post_group,
       COUNT(*)                                                  AS total_posts,
       ROUND(AVG(GetViews(t.post_id)), 1)                        AS avg_views,
       ROUND(AVG((SELECT COUNT(*) FROM likes l    WHERE l.post_id = t.post_id)), 1) AS avg_likes,
       ROUND(AVG((SELECT COUNT(*) FROM comments c WHERE c.post_id = t.post_id)), 1) AS avg_comments,
       ROUND(AVG((SELECT COUNT(*) FROM shares s   WHERE s.post_id = t.post_id)), 1) AS avg_shares,
       ROUND(AVG(100 * GetEngagement(t.post_id) / NULLIF(GetViews(t.post_id), 0)), 1) AS avg_engagement_rate
FROM (SELECT post_id,
             CASE WHEN negative > positive THEN 'Negative'
                  WHEN positive > negative THEN 'Positive'
                  ELSE 'Mixed' END AS post_group
      FROM post_sentiment) t
GROUP BY t.post_group
ORDER BY t.post_group;

-- ------------------------------------------------------------
-- Query 18: Number of posts deleted each month
-- ------------------------------------------------------------
SELECT DATE_FORMAT(deleted_at, '%Y-%m') AS deleted_month,
       COUNT(*) AS deleted_posts
FROM posts_archive
GROUP BY DATE_FORMAT(deleted_at, '%Y-%m')
ORDER BY deleted_month;

-- ------------------------------------------------------------
-- Query 19: Average engagement of deleted posts and kept posts
-- ------------------------------------------------------------
SELECT 'Kept' AS post_group,
       COUNT(*) AS total_posts,
       ROUND(AVG(GetEngagement(post_id)), 2) AS avg_engagement,
       ROUND(AVG(GetViews(post_id)), 1)      AS avg_views
FROM posts
UNION ALL
SELECT 'Deleted', COUNT(*), ROUND(AVG(engagement), 2), ROUND(AVG(views), 1)
FROM posts_archive;
