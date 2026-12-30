# Future work: queries and results

> File 5 is now part of files 1-3. The old files are in Git, in commit c7bfd8b.

These results come from a fresh database: files 1, 2 and 5, with file 5 run in full before the queries.

**How to read the results:** the views, the 146 negative comments and the 20 deleted posts are made up for this project. The results show that the queries work. They are not findings about real social media.

**Compared with queries 1-10 in the report:** file 5 adds 146 comments, so total interactions go from 3,703 to 3,849. Run `3_DQL.sql` before file 5 to get the results in the report. Queries 12-14 also give slightly different numbers the first time file 5 runs, because the negative comments are added after them in the file.

## Post views and engagement rate

Engagement rate = engagement / views x 100.

### Query 11: Top 10 posts with the most views

```sql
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
```

| post_id | author | post_type | content | total_views | unique_viewers |
|---|---|---|---|---|---|
| 99 | alex_moves | video | Stretching helps my back | 87 | 63 |
| 306 | pich_pics | video | My mom's curry recipe | 83 | 62 |
| 56 | dara.travels | video | My voice is gone after karaoke | 82 | 62 |
| 95 | aisyah_my | video | Looking for two more players on Sunday | 79 | 57 |
| 251 | sophea_music | video | Training in the rain | 76 | 60 |
| 38 | alex_moves | video | Training with the team this evening | 74 | 52 |
| 312 | thao_vlog | video | A day trip to Bali | 72 | 60 |
| 277 | nurul_studio | video | Reading about Python script tonight | 69 | 58 |
| 9 | visal_photo | video | Spicy papaya salad challenge | 68 | 42 |
| 262 | tuan_studio | photo | Rainy evening in Kep | 68 | 52 |

### Query 12: Top 10 posts with the highest engagement rate

```sql
SELECT post_id,
       content,
       GetEngagement(post_id) AS engagement,
       GetViews(post_id)      AS views,
       ROUND(100 * GetEngagement(post_id) / NULLIF(GetViews(post_id), 0), 1) AS engagement_rate
FROM posts
ORDER BY engagement_rate DESC, post_id
LIMIT 10;
```

| post_id | content | engagement | views | engagement_rate |
|---|---|---|---|---|
| 19 | Weekend trip to Kampot by the river | 12 | 17 | 70.6 |
| 288 | Found a blue jacket on sale | 16 | 27 | 59.3 |
| 386 | Black and white walk in Penang | 11 | 20 | 55.0 |
| 248 | Simple blue outfit for class | 24 | 44 | 54.5 |
| 246 | Exploring the old streets of Seoul | 10 | 19 | 52.6 |
| 375 | Sunset view from Bangkok | 11 | 21 | 52.4 |
| 111 | Found a red jacket on sale | 14 | 27 | 51.9 |
| 183 | Found a grey jacket on sale | 18 | 35 | 51.4 |
| 384 | Weekend escape to Tokyo | 26 | 51 | 51.0 |
| 149 | My mom's spring rolls recipe | 15 | 30 | 50.0 |

### Query 13: Average engagement rate for each post type

```sql
SELECT post_type,
       COUNT(*)                   AS total_posts,
       ROUND(AVG(GetViews(post_id)), 1) AS avg_views,
       ROUND(AVG(100 * GetEngagement(post_id) / NULLIF(GetViews(post_id), 0)), 1) AS avg_engagement_rate
FROM posts
GROUP BY post_type
ORDER BY avg_engagement_rate DESC;
```

| post_type | total_posts | avg_views | avg_engagement_rate |
|---|---|---|---|
| video | 120 | 39.7 | 35.1 |
| photo | 168 | 29.1 | 33.5 |
| text | 112 | 17.5 | 25.7 |

### Query 14: Where views come from

```sql
SELECT source,
       COUNT(*) AS total_views,
       ROUND(100 * COUNT(*) / (SELECT COUNT(*) FROM post_views), 1) AS percent
FROM post_views
GROUP BY source
ORDER BY total_views DESC;
```

| source | total_views | percent |
|---|---|---|
| feed | 4811 | 41.4 |
| hashtag | 3198 | 27.5 |
| profile | 2556 | 22.0 |
| share | 1056 | 9.1 |

## Sentiment of comments

Each comment is labelled positive, negative or neutral with word lists.

### Query 15: Top 10 most negative posts, with the reasons

```sql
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
```

| post_id | post_type | content | positive | negative | neutral | negative_percent | reasons |
|---|---|---|---|---|---|---|---|
| 19 | photo | Weekend trip to Kampot by the river | 1 | 8 | 0 | 88.9 | misleading, poor quality, price, rude people, slow service, too crowded |
| 256 | text | Street banh mi near the market | 0 | 8 | 1 | 88.9 | poor quality, price, rude people, slow service |
| 273 | photo | Finally visited Bangkok | 1 | 8 | 0 | 88.9 | poor quality, price, rude people, slow service, too crowded |
| 340 | photo | Trying lok lak at a new place | 2 | 8 | 0 | 80.0 | misleading, poor quality, price, rude people, slow service |
| 167 | photo | Trying grilled chicken at a new place | 2 | 7 | 0 | 77.8 | misleading, poor quality, price, rude people, slow service |
| 288 | text | Found a blue jacket on sale | 2 | 7 | 0 | 77.8 | misleading, poor quality, price, rude people |
| 391 | photo | Street fried rice near the market | 2 | 7 | 0 | 77.8 | misleading, poor quality, price, rude people, slow service |
| 119 | video | Trying noodle soup at a new place | 3 | 7 | 0 | 70.0 | misleading, poor quality, price, rude people, slow service |
| 183 | photo | Found a grey jacket on sale | 2 | 7 | 1 | 70.0 | misleading, poor quality, price, rude people |
| 192 | video | Finally visited Bali | 2 | 7 | 1 | 70.0 | misleading, price, rude people, slow service, too crowded |

### Query 16: Most common reasons for negative comments

```sql
SELECT reason,
       COUNT(*) AS total_comments
FROM comment_sentiment
WHERE sentiment = 'negative'
GROUP BY reason
ORDER BY total_comments DESC, reason;
```

| reason | total_comments |
|---|---|
| poor quality | 39 |
| price | 30 |
| slow service | 29 |
| rude people | 21 |
| misleading | 18 |
| too crowded | 9 |

### Query 17: What makes a post negative?

```sql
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
```

| post_group | total_posts | avg_views | avg_likes | avg_comments | avg_shares | avg_engagement_rate |
|---|---|---|---|---|---|---|
| Mixed | 29 | 16.2 | 2.7 | 1.2 | 0.4 | 26.8 |
| Negative | 25 | 31.3 | 4.5 | 8.1 | 0.9 | 44.4 |
| Positive | 328 | 31.1 | 6.2 | 2.9 | 1.2 | 32.3 |

## Archive of deleted posts

Triggers copy posts and comments to the archive before they are deleted.

### Query 18: Number of posts deleted each month

```sql
SELECT DATE_FORMAT(deleted_at, '%Y-%m') AS deleted_month,
       COUNT(*) AS deleted_posts
FROM posts_archive
GROUP BY DATE_FORMAT(deleted_at, '%Y-%m')
ORDER BY deleted_month;
```

| deleted_month | deleted_posts |
|---|---|
| 2026-07 | 2 |
| 2026-08 | 5 |
| 2026-09 | 4 |
| 2026-10 | 4 |
| 2026-11 | 4 |
| 2026-12 | 1 |

### Query 19: Average engagement of deleted posts and kept posts

```sql
SELECT 'Kept' AS post_group,
       COUNT(*) AS total_posts,
       ROUND(AVG(GetEngagement(post_id)), 2) AS avg_engagement,
       ROUND(AVG(GetViews(post_id)), 1)      AS avg_views
FROM posts
UNION ALL
SELECT 'Deleted', COUNT(*), ROUND(AVG(engagement), 2), ROUND(AVG(views), 1)
FROM posts_archive;
```

| post_group | total_posts | avg_engagement | avg_views |
|---|---|---|---|
| Kept | 400 | 9.62 | 29.1 |
| Deleted | 20 | 5.90 | 24.2 |

## Feed

Score = 10 if the user follows the author + 5 for each hashtag that is one of the user's 3 most-liked hashtags + engagement / 5 - 1 for every 30 days of age (at most 10).

**Why only the 3 most-liked hashtags:** at first we counted every hashtag the user had liked before. A typical user had liked almost all of them, so 95% of posts got the bonus. With only the top 3, 44% of posts get it, and the feeds are more personal: post 78 was in the top 10 of 49 users before, and of 23 users now.

On average, 7 of a user's top 10 posts are by people they follow.

### Top 10 posts for user 3

```sql
CALL GetFeed(3, 10);
```

| post_id | author | content | score | why |
|---|---|---|---|---|
| 78 | weiling_sg | Cleaning out my wardrobe | 19.6 | you follow weiling_sg, you often like #cambodia, 27 interactions |
| 97 | weiling_sg | Editing photos until midnight | 18.5 | you follow weiling_sg, you often like #cambodia, 18 interactions |
| 185 | weiling_sg | Late night lok lak with friends | 17.8 | you follow weiling_sg, you often like #food, 26 interactions |
| 308 | sambath.travel | Street noodle soup near the market | 17.3 | you often like #cambodia #food #friends, 14 interactions |
| 80 | maly.style | Best noodle soup near my house | 16.8 | you often like #cambodia #food #friends, 13 interactions |
| 247 | weiling_sg | Street fish amok near the market | 16.5 | you follow weiling_sg, you often like #food, 15 interactions |
| 145 | somchai.zone | My favorite black shoes | 14.7 | you follow somchai.zone, you often like #friends, 16 interactions |
| 43 | aisyah_my | Street food tour with friends | 14.4 | you often like #cambodia #food #friends, 9 interactions |
| 68 | weiling_sg | Cooking for my family tonight | 14.4 | you follow weiling_sg, you often like #food, 3 interactions |
| 46 | weiling_sg | New boots, ready for the season | 13.8 | you follow weiling_sg, you often like #cambodia, 6 interactions |
