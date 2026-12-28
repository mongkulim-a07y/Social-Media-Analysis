CREATE USER IF NOT EXISTS 'social_app'@'localhost' IDENTIFIED BY 'ChooseNewPassword1!';
GRANT SELECT, INSERT, UPDATE, DELETE, EXECUTE ON social_media.* TO 'social_app'@'localhost';
