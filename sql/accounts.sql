-- The 2 accounts of the app. Run as root, after files 1 and 2.
-- It can be run again safely: an account that already exists keeps its password.

-- This account can read but not change data
CREATE USER IF NOT EXISTS 'viewer'@'localhost' IDENTIFIED BY 'viewer123';
GRANT SELECT, EXECUTE ON social_media.* TO 'viewer'@'localhost';

-- This account can also change data
CREATE USER IF NOT EXISTS 'social_app'@'localhost' IDENTIFIED BY 'ChooseNewPassword1!';
GRANT SELECT, INSERT, UPDATE, DELETE, EXECUTE ON social_media.* TO 'social_app'@'localhost';
