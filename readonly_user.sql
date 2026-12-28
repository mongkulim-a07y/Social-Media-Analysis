-- Run once in MySQL Workbench (as root). This account can read but not change data.
CREATE USER IF NOT EXISTS 'viewer'@'localhost' IDENTIFIED BY 'viewer123';
GRANT SELECT, EXECUTE ON social_media.* TO 'viewer'@'localhost';
