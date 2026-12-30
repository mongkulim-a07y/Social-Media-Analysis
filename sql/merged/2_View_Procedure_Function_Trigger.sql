-- interactions view, GetUserStats procedure, and triggers: Bou Kolheng
-- user_summary view, GetPostsByHashtag procedure, and both functions: added for the project
-- post_sentiment view, GetViews function, GetFeed procedure, and archive triggers: future work
-- Run 1_DDL.sql first, then run this file
USE social_media;

-- ========== 1. VIEW: likes, comments, and shares together ==========
DROP VIEW IF EXISTS interactions;

CREATE VIEW interactions AS
SELECT 'like' AS interaction_type, user_id, post_id, created_at FROM likes
UNION ALL
SELECT 'comment', user_id, post_id, created_at FROM comments
UNION ALL
SELECT 'share', user_id, post_id, created_at FROM shares;

-- Test: count each type of interaction
SELECT interaction_type, COUNT(*) AS total
FROM interactions
GROUP BY interaction_type;

-- ========== VIEW 2: summary of every user ==========
DROP VIEW IF EXISTS user_summary;

CREATE VIEW user_summary AS
SELECT u.user_id,
       u.username,
       u.country,
       (SELECT COUNT(*) FROM posts p
         WHERE p.user_id = u.user_id) AS total_posts,
       (SELECT COUNT(*) FROM follows f
         WHERE f.followee_id = u.user_id) AS followers,
       (SELECT COUNT(*) FROM interactions i
         JOIN posts p ON i.post_id = p.post_id
         WHERE p.user_id = u.user_id) AS engagement_received
FROM users u;

-- Test: the 5 users whose posts received the most engagement
SELECT * FROM user_summary
ORDER BY engagement_received DESC, username
LIMIT 5;

-- ========== VIEW: sentiment of every post ==========
-- Only posts that have labelled comments are shown
DROP VIEW IF EXISTS post_sentiment;

CREATE VIEW post_sentiment AS
SELECT c.post_id,
       SUM(s.sentiment = 'positive') AS positive,
       SUM(s.sentiment = 'negative') AS negative,
       SUM(s.sentiment = 'neutral')  AS neutral,
       ROUND(100 * SUM(s.sentiment = 'negative') / COUNT(*), 1) AS negative_percent
FROM comments c
JOIN comment_sentiment s ON c.comment_id = s.comment_id
GROUP BY c.post_id;

-- Test: number of comments with each sentiment
SELECT sentiment, COUNT(*) AS total_comments
FROM comment_sentiment
GROUP BY sentiment
ORDER BY total_comments DESC;

-- ========== 2. PROCEDURE: one user's posts, followers, likes received ==========
DROP PROCEDURE IF EXISTS GetUserStats;

DELIMITER //
CREATE PROCEDURE GetUserStats(IN p_user_id INT)
BEGIN
    SELECT
        u.user_id,
        u.username,
        (SELECT COUNT(*) FROM posts p
          WHERE p.user_id = u.user_id) AS total_posts,
        (SELECT COUNT(*) FROM follows f
          WHERE f.followee_id = u.user_id) AS total_followers,
        (SELECT COUNT(*) FROM likes l
          JOIN posts p ON l.post_id = p.post_id
          WHERE p.user_id = u.user_id) AS total_likes_received
    FROM users u
    WHERE u.user_id = p_user_id;
END //
DELIMITER ;

-- Test: show the stats of user 3
CALL GetUserStats(3);

-- ========== PROCEDURE 2: newest posts with one hashtag ==========
DROP PROCEDURE IF EXISTS GetPostsByHashtag;

DELIMITER //
CREATE PROCEDURE GetPostsByHashtag(IN p_tag VARCHAR(50), IN p_limit INT)
BEGIN
    SELECT p.post_id,
           u.username,
           p.content,
           p.post_type,
           p.created_at
    FROM posts p
    JOIN users u          ON p.user_id = u.user_id
    JOIN post_hashtags ph ON p.post_id = ph.post_id
    JOIN hashtags h       ON ph.hashtag_id = h.hashtag_id
    WHERE h.tag_name = p_tag
    ORDER BY p.created_at DESC
    LIMIT p_limit;
END //
DELIMITER ;

-- Test: the 5 newest posts with the hashtag 'food'
CALL GetPostsByHashtag('food', 5);

-- ========== FUNCTION: engagement of one post ==========
DROP FUNCTION IF EXISTS GetEngagement;

DELIMITER //
CREATE FUNCTION GetEngagement(p_post_id INT)
RETURNS INT
DETERMINISTIC
BEGIN
    RETURN (SELECT COUNT(*) FROM likes    WHERE post_id = p_post_id)
         + (SELECT COUNT(*) FROM comments WHERE post_id = p_post_id)
         + (SELECT COUNT(*) FROM shares   WHERE post_id = p_post_id);
END //
DELIMITER ;

-- Test 1: engagement of post 78
SELECT GetEngagement(78) AS engagement;

-- Test 2: use the function inside a query
SELECT post_id, content, GetEngagement(post_id) AS engagement
FROM posts
ORDER BY engagement DESC, post_id
LIMIT 3;

-- ========== FUNCTION: number of views of one post ==========
DROP FUNCTION IF EXISTS GetViews;

DELIMITER //
CREATE FUNCTION GetViews(p_post_id INT)
RETURNS INT
DETERMINISTIC
BEGIN
    RETURN (SELECT COUNT(*) FROM post_views WHERE post_id = p_post_id);
END //
DELIMITER ;

-- Test: views of post 78
SELECT GetViews(78) AS views;

-- ========== FUNCTION 2: activity level of one user ==========
DROP FUNCTION IF EXISTS GetActivityLevel;

DELIMITER //
CREATE FUNCTION GetActivityLevel(p_user_id INT)
RETURNS VARCHAR(20)
DETERMINISTIC
BEGIN
    DECLARE post_count INT;

    SELECT COUNT(*) INTO post_count
    FROM posts
    WHERE user_id = p_user_id;

    IF post_count = 0 THEN
        RETURN 'Inactive';
    ELSEIF post_count < 5 THEN
        RETURN 'Casual';
    ELSE
        RETURN 'Active';
    END IF;
END //
DELIMITER ;

-- Test 1: activity level of user 25
SELECT GetActivityLevel(25) AS activity_level;

-- Test 2: number of users at each activity level
SELECT GetActivityLevel(user_id) AS activity_level,
       COUNT(*) AS total_users
FROM users
GROUP BY activity_level
ORDER BY total_users DESC, activity_level;

-- ========== PROCEDURE: the best posts for one user ==========
-- Each post gets a score:
--   +10  if the user follows the author
--   + 5  for each hashtag of the post that is one of the user's 3 most-liked hashtags
--   + engagement / 5  (popular posts go up a little: at most about 5 points)
--   - 1  for every 30 days of age, at most 10
-- Age is counted from the newest post, not from today, so the result is repeatable.
-- The user's own posts are never shown. Deleted posts are not in the posts table.
-- Why only 3: most users have liked nearly every hashtag at least once,
-- so counting all of them would give almost every post the bonus.
-- Example: followed author, 2 favorite hashtags, 20 engagement, 60 days old
--          = 10 + 5*2 + 20/5 - 2 = 22 points
DROP PROCEDURE IF EXISTS GetFeed;

DELIMITER //
CREATE PROCEDURE GetFeed(IN p_user_id INT, IN p_limit INT)
BEGIN
    WITH top_tags AS (        -- the 3 hashtags the user liked the most
        SELECT ph.hashtag_id
        FROM likes l
        JOIN post_hashtags ph ON l.post_id = ph.post_id
        WHERE l.user_id = p_user_id
        GROUP BY ph.hashtag_id
        ORDER BY COUNT(*) DESC, ph.hashtag_id   -- the ID decides when 2 hashtags are tied
        LIMIT 3
    ),
    matches AS (              -- how many of those hashtags each post has
        SELECT ph.post_id,
               COUNT(*) AS tag_count,
               GROUP_CONCAT(CONCAT('#', h.tag_name) ORDER BY h.tag_name SEPARATOR ' ') AS tag_names
        FROM post_hashtags ph
        JOIN top_tags t ON ph.hashtag_id = t.hashtag_id
        JOIN hashtags h ON ph.hashtag_id = h.hashtag_id
        GROUP BY ph.post_id
    ),
    parts AS (                -- the numbers we need for the score
        SELECT p.post_id,
               u.username AS author,
               p.content,
               f.follower_id IS NOT NULL AS is_followed,
               COALESCE(m.tag_count, 0)  AS tag_count,
               m.tag_names,
               GetEngagement(p.post_id)  AS engagement,
               DATEDIFF((SELECT MAX(created_at) FROM posts), p.created_at) AS days_old
        FROM posts p
        JOIN users u        ON p.user_id = u.user_id
        LEFT JOIN follows f ON f.followee_id = p.user_id AND f.follower_id = p_user_id
        LEFT JOIN matches m ON p.post_id = m.post_id
        WHERE p.user_id <> p_user_id
    )
    SELECT post_id,
           author,
           content,
           ROUND(10 * is_followed + 5 * tag_count + engagement / 5
                 - LEAST(days_old / 30, 10), 1) AS score,
           CONCAT_WS(', ',
               IF(is_followed, CONCAT('you follow ', author), NULL),
               IF(tag_count > 0, CONCAT('you often like ', tag_names), NULL),
               CONCAT(engagement, ' interactions')) AS why
    FROM parts
    ORDER BY score DESC, post_id
    LIMIT p_limit;
END //
DELIMITER ;

-- Test: the top 10 posts for user 3
CALL GetFeed(3, 10);

-- ========== 3. TRIGGER: stop users from following themselves ==========
DROP TRIGGER IF EXISTS prevent_self_follow_insert;
DROP TRIGGER IF EXISTS prevent_self_follow_update;

DELIMITER //
CREATE TRIGGER prevent_self_follow_insert
BEFORE INSERT ON follows
FOR EACH ROW
BEGIN
    IF NEW.follower_id = NEW.followee_id THEN
        SIGNAL SQLSTATE '45000'
            SET MESSAGE_TEXT = 'Users cannot follow themselves';
    END IF;
END //

-- Also block changing an existing follow into a self-follow
CREATE TRIGGER prevent_self_follow_update
BEFORE UPDATE ON follows
FOR EACH ROW
BEGIN
    IF NEW.follower_id = NEW.followee_id THEN
        SIGNAL SQLSTATE '45000'
            SET MESSAGE_TEXT = 'Users cannot follow themselves';
    END IF;
END //
DELIMITER ;

-- Test: remove the "--" on the next line and run it alone. It should show an error.
-- INSERT INTO follows (follower_id, followee_id) VALUES (1, 1);

-- ========== TRIGGERS: copy the rows before they are deleted ==========
-- ON DELETE CASCADE does not start the triggers of the child table.
-- So the posts trigger must copy the post's comments itself,
-- and the users trigger must copy the user's posts and comments itself.
DROP TRIGGER IF EXISTS archive_comment_delete;
DROP TRIGGER IF EXISTS archive_post_delete;
DROP TRIGGER IF EXISTS archive_user_delete;

DELIMITER //
-- 1. A comment is deleted
CREATE TRIGGER archive_comment_delete
BEFORE DELETE ON comments
FOR EACH ROW
BEGIN
    INSERT INTO comments_archive (comment_id, post_id, user_id, comment_text, created_at)
    VALUES (OLD.comment_id, OLD.post_id, OLD.user_id, OLD.comment_text, OLD.created_at);
END //

-- 2. A post is deleted: copy the post and all its comments
CREATE TRIGGER archive_post_delete
BEFORE DELETE ON posts
FOR EACH ROW
BEGIN
    INSERT INTO posts_archive (post_id, user_id, content, post_type, created_at, engagement, views)
    VALUES (OLD.post_id, OLD.user_id, OLD.content, OLD.post_type, OLD.created_at,
            GetEngagement(OLD.post_id), GetViews(OLD.post_id));

    INSERT INTO comments_archive (comment_id, post_id, user_id, comment_text, created_at)
    SELECT comment_id, post_id, user_id, comment_text, created_at
    FROM comments
    WHERE post_id = OLD.post_id;
END //

-- 3. A user is deleted: copy the user's posts, the comments on those posts,
--    and the user's comments on other posts (OR copies each comment only once)
CREATE TRIGGER archive_user_delete
BEFORE DELETE ON users
FOR EACH ROW
BEGIN
    INSERT INTO posts_archive (post_id, user_id, content, post_type, created_at, engagement, views)
    SELECT post_id, user_id, content, post_type, created_at,
           GetEngagement(post_id), GetViews(post_id)
    FROM posts
    WHERE user_id = OLD.user_id;

    INSERT INTO comments_archive (comment_id, post_id, user_id, comment_text, created_at)
    SELECT comment_id, post_id, user_id, comment_text, created_at
    FROM comments
    WHERE user_id = OLD.user_id
       OR post_id IN (SELECT post_id FROM posts WHERE user_id = OLD.user_id);
END //
DELIMITER ;

-- Test: remove the "--" on the next 2 lines and run them alone.
-- DELETE FROM posts WHERE post_id = 100;
-- SELECT * FROM posts_archive WHERE post_id = 100;
