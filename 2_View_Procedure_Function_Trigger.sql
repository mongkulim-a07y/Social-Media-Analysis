-- interactions view, GetUserStats procedure, and triggers: Bou Kolheng
-- user_summary view, GetPostsByHashtag procedure, and both functions: added for the project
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
