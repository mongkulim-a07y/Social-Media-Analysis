-- Social Media Data Analysis (MySQL)
-- DML: insert, update, delete
-- Prepared by: Moeurn MengKeang
-- Run last, because it changes the sample data.
-- To start again with clean data, run files 1 and 2 again.

USE social_media;

-- ========== INSERT ==========

-- INSERT 1 (simple)
INSERT INTO users (username, gender, country)
VALUES ('srey_pich', 'Female', 'Cambodia');

-- INSERT 2 (two tables: users + posts)
INSERT INTO posts (user_id, content, post_type)
SELECT user_id, 'Visiting Siem Reap this weekend', 'photo'
FROM users
WHERE username = 'srey_pich';

-- ========== UPDATE ==========

-- UPDATE 1 (simple)
UPDATE posts
SET content = 'Morning yoga before work'
WHERE post_id = 1;

-- UPDATE 2 (two tables: posts + users)
UPDATE posts p
JOIN users u ON p.user_id = u.user_id
SET p.content = CONCAT(p.content, ' (edited)')
WHERE u.username = 'piseth_code';

-- ========== DELETE ==========

-- DELETE 1 (simple)
DELETE FROM posts
WHERE post_id = 100;

-- DELETE 2 (two tables: comments + users)
DELETE c
FROM comments c
JOIN users u ON c.user_id = u.user_id
WHERE u.username = 'vannak99';
