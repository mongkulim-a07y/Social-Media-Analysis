-- Social Media Data Analysis (MySQL)
-- YouTube data: a second, empty database for real YouTube videos and comments
-- Run as root, after accounts.sql.
-- It never touches the social_media database, so the report's results stay the same.
-- Then fill it with tools/get_youtube.py and tools/import_csv.py. See the README.
-- This file can be run again safely: it keeps the data.

CREATE DATABASE IF NOT EXISTS social_media_real;
USE social_media_real;

-- ========== TABLES: the same 8 main tables as 1_DDL.sql ==========
-- users = the channel and the commenters, posts = videos.
-- likes, shares and follows stay empty, because YouTube does not say who liked a video.
CREATE TABLE IF NOT EXISTS users (
    user_id    INT AUTO_INCREMENT,
    username   VARCHAR(50) NOT NULL,
    gender     ENUM('Male', 'Female', 'Other'),
    country    VARCHAR(50),
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (user_id),
    UNIQUE (username)
);

CREATE TABLE IF NOT EXISTS hashtags (
    hashtag_id INT AUTO_INCREMENT,
    tag_name   VARCHAR(50) NOT NULL,
    PRIMARY KEY (hashtag_id),
    UNIQUE (tag_name)
);

CREATE TABLE IF NOT EXISTS posts (
    post_id    INT AUTO_INCREMENT,
    user_id    INT NOT NULL,
    content    TEXT NOT NULL,
    post_type  ENUM('text', 'photo', 'video') NOT NULL DEFAULT 'text',
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (post_id),
    FOREIGN KEY (user_id) REFERENCES users(user_id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS comments (
    comment_id   INT AUTO_INCREMENT,
    post_id      INT NOT NULL,
    user_id      INT NOT NULL,
    comment_text TEXT NOT NULL,
    created_at   DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (comment_id),
    FOREIGN KEY (post_id) REFERENCES posts(post_id) ON DELETE CASCADE,
    FOREIGN KEY (user_id) REFERENCES users(user_id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS likes (
    user_id    INT,
    post_id    INT,
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (user_id, post_id),
    FOREIGN KEY (user_id) REFERENCES users(user_id) ON DELETE CASCADE,
    FOREIGN KEY (post_id) REFERENCES posts(post_id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS follows (
    follower_id INT,
    followee_id INT,
    created_at  DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (follower_id, followee_id),
    FOREIGN KEY (follower_id) REFERENCES users(user_id) ON DELETE CASCADE,
    FOREIGN KEY (followee_id) REFERENCES users(user_id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS post_hashtags (
    post_id    INT,
    hashtag_id INT,
    PRIMARY KEY (post_id, hashtag_id),
    FOREIGN KEY (post_id) REFERENCES posts(post_id) ON DELETE CASCADE,
    FOREIGN KEY (hashtag_id) REFERENCES hashtags(hashtag_id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS shares (
    share_id   INT AUTO_INCREMENT,
    user_id    INT NOT NULL,
    post_id    INT NOT NULL,
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (share_id),
    FOREIGN KEY (user_id) REFERENCES users(user_id) ON DELETE CASCADE,
    FOREIGN KEY (post_id) REFERENCES posts(post_id) ON DELETE CASCADE
);

-- The same table as in 1_DDL.sql
CREATE TABLE IF NOT EXISTS comment_sentiment (
    comment_id INT,
    sentiment  ENUM('positive', 'negative', 'neutral') NOT NULL,
    reason     VARCHAR(100),
    PRIMARY KEY (comment_id),
    FOREIGN KEY (comment_id) REFERENCES comments(comment_id) ON DELETE CASCADE
);

-- New: the totals that YouTube shows for each video (one-to-one with posts)
-- NULL means the channel hides this number
CREATE TABLE IF NOT EXISTS post_totals (
    post_id    INT,
    views      BIGINT,
    likes      BIGINT,
    comments   BIGINT,
    fetched_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (post_id),
    FOREIGN KEY (post_id) REFERENCES posts(post_id) ON DELETE CASCADE
);

-- New: is the video a Short? A video with no row here is "Unknown"
CREATE TABLE IF NOT EXISTS video_types (
    post_id    INT,
    video_type ENUM('Short', 'Normal') NOT NULL,
    PRIMARY KEY (post_id),
    FOREIGN KEY (post_id) REFERENCES posts(post_id) ON DELETE CASCADE
);

-- New: how long each video is, in seconds
CREATE TABLE IF NOT EXISTS video_lengths (
    post_id INT,
    seconds INT NOT NULL,
    PRIMARY KEY (post_id),
    FOREIGN KEY (post_id) REFERENCES posts(post_id) ON DELETE CASCADE
);

-- New: the topic of each video, chosen by Gemini from the title (tools/label_topics.py)
CREATE TABLE IF NOT EXISTS video_topics (
    post_id INT,
    topic   VARCHAR(50) NOT NULL,
    PRIMARY KEY (post_id),
    FOREIGN KEY (post_id) REFERENCES posts(post_id) ON DELETE CASCADE
);

-- New: every channel that was downloaded, also after its videos were deleted
-- SET NULL: deleting the user keeps the channel and its history. The next download connects them again.
CREATE TABLE IF NOT EXISTS channels (
    channel_id INT AUTO_INCREMENT,
    name       VARCHAR(50) NOT NULL,
    youtube_id VARCHAR(50),
    user_id    INT,
    PRIMARY KEY (channel_id),
    UNIQUE (youtube_id),
    UNIQUE (user_id),
    FOREIGN KEY (user_id) REFERENCES users(user_id) ON DELETE SET NULL
);

-- New: the totals of each channel on each day, to see how it grows. The newest row has the current totals.
-- YouTube only gives the number of subscribers, not who they are. NULL means the channel hides it.
-- The tools delete rows older than 30 days, because YouTube does not let you keep them longer.
CREATE TABLE IF NOT EXISTS channel_history (
    channel_id  INT,
    saved_on    DATE,
    subscribers BIGINT,
    views       BIGINT,
    videos      INT,
    PRIMARY KEY (channel_id, saved_on),
    FOREIGN KEY (channel_id) REFERENCES channels(channel_id) ON DELETE CASCADE
);

-- An older version had the table channel_totals. Move its numbers to channel_history, then remove it.
-- CREATE makes an empty one if it is not there, so the next lines always work.
CREATE TABLE IF NOT EXISTS channel_totals (user_id INT, subscribers BIGINT, fetched_at DATETIME);
INSERT IGNORE INTO channels (name, user_id)
SELECT u.username, u.user_id FROM channel_totals t JOIN users u ON t.user_id = u.user_id;
INSERT IGNORE INTO channel_history (channel_id, saved_on, subscribers)
SELECT c.channel_id, DATE(t.fetched_at), t.subscribers FROM channel_totals t JOIN channels c ON t.user_id = c.user_id;
DROP TABLE channel_totals;

-- ========== VIEWS: the same as file 2 ==========
DROP VIEW IF EXISTS interactions;
CREATE VIEW interactions AS
SELECT 'like' AS interaction_type, user_id, post_id, created_at FROM likes
UNION ALL
SELECT 'comment', user_id, post_id, created_at FROM comments
UNION ALL
SELECT 'share', user_id, post_id, created_at FROM shares;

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

-- ========== FUNCTIONS: the same names, but they read the YouTube totals ==========
DROP FUNCTION IF EXISTS GetViews;
DROP FUNCTION IF EXISTS GetEngagement;

DELIMITER //
CREATE FUNCTION GetViews(p_post_id INT)
RETURNS BIGINT
DETERMINISTIC
BEGIN
    RETURN (SELECT views FROM post_totals WHERE post_id = p_post_id);
END //

-- Engagement = likes + comments. YouTube does not give the number of shares.
CREATE FUNCTION GetEngagement(p_post_id INT)
RETURNS BIGINT
DETERMINISTIC
BEGIN
    RETURN (SELECT likes + COALESCE(comments, 0) FROM post_totals WHERE post_id = p_post_id);
END //
DELIMITER ;

-- ========== PERMISSIONS: the same 2 accounts as the sample database ==========
GRANT SELECT, EXECUTE ON social_media_real.* TO 'viewer'@'localhost';
GRANT SELECT, INSERT, UPDATE, DELETE, EXECUTE ON social_media_real.* TO 'social_app'@'localhost';

-- Check: 15 tables and 3 views
SHOW FULL TABLES;
