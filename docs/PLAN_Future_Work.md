# Plan: Future work for Social Media Data Analysis

Give this file to Claude Code in the root of the repo
`mongkulim-a07y/Social-Media-Analysis`. Work through the phases in order, one at a time.
After each phase, stop, show what changed and how it was tested, and wait for my OK.

## Context

- University database project (course: Database Analysis and Design, lecturer Kak Soky, PhD).
- MySQL 8. Database name: `social_media`.
- SQL files in `sql/`, run in this order:
  1. `1_DDL.sql`: 8 tables, 11 foreign keys (all `ON DELETE CASCADE`), sample data
     (100 users, 400 posts, 1037 comments, 2246 likes, 420 shares, 500 follows, 15 hashtags)
  2. `2_View_Procedure_Function_Trigger.sql`: views `interactions` and `user_summary`,
     procedures `GetUserStats` and `GetPostsByHashtag`, functions `GetEngagement` and
     `GetActivityLevel`, triggers `prevent_self_follow_insert` / `_update`
  3. `3_DQL.sql`: queries 1-10
  4. `4_DML.sql`: insert / update / delete examples
- Web app: Python + Streamlit (`app.py`, `modern.py`), with a dashboard, a Manage data page,
  and an AI assistant (Gemini or Ollama). It uses 2 MySQL accounts: `viewer` (SELECT, EXECUTE
  only) and `social_app` (changes data).
- These ideas come from the lecturer's feedback after our presentation.

## Rules

- **Do not change files 1 to 4.** The report and slides show their exact results.
  Put all new SQL in a new file: `sql/5_Future_Work.sql`, run after file 2.
  It must run again safely (`DROP ... IF EXISTS`, `CREATE TABLE IF NOT EXISTS`, and so on).
- Teacher's style for functions: `DETERMINISTIC`, never `READS SQL DATA`.
  Use `DELIMITER //` around procedures, functions, and triggers.
- New sample data must be repeatable: generate it with a fixed random seed
  and save it as plain `INSERT` statements in the SQL file.
- Keep the app working the whole time. Add new features as new tabs or sections.
- Give the `viewer` account only the permissions it needs (SELECT, EXECUTE) on new objects.
- Never put API keys or passwords in the repo.
- Test every phase: run the SQL on a fresh database (files 1, 2, 5), run the new queries,
  and show their results. Then start the app and check the new page has no errors.
- Keep code simple and commented. This is a student project that we must explain in class.

## Phase 1 - Post views and engagement rate

Goal: know how many users saw each post, not only who liked it.

- New table `post_views (view_id PK AUTO_INCREMENT, user_id FK, post_id FK, source ENUM('feed','profile','hashtag','share'), viewed_at DATETIME)`.
- Sample data: about 8,000 to 12,000 views. Every like, comment, and share must have a view
  by the same user before it, so the data makes sense. Add extra views with no interaction.
- Function `GetViews(p_post_id INT) RETURNS INT DETERMINISTIC`.
- Queries: views per post (top 10), engagement rate per post
  (`GetEngagement(post_id) / GetViews(post_id)`), average engagement rate by post type,
  and views by source.
- App: on the dashboard, add a "Views" tile and an "Engagement rate by post type" chart.

## Phase 2 - Sentiment analysis of comments

Goal: find whether reactions to a post are positive or negative, and **why**.

- Add a new table `comment_sentiment (comment_id PK FK, sentiment ENUM('positive','negative','neutral'), reason VARCHAR(100))`. Do not change the `comments` table.
- Labeling script `tools/label_sentiment.py`:
  - First, a simple keyword method that always works (lists of positive and negative words).
  - Optional: if a Gemini key exists, use the AI for better labels and a short reason
    (for example "price", "slow service", "great photo").
  - Save the results as INSERT statements in `5_Future_Work.sql`, so no AI is needed to rebuild.
  - Some sample comments may be too neutral. If needed, add about 150 realistic negative
    comments to a few chosen posts, so the analysis has something to find.
- View `post_sentiment`: post_id, positive, negative, neutral, and the share of negative comments.
- Queries:
  - the most negative posts
  - the most common reasons for negative comments
  - **"What makes a post negative?"**: compare negative and positive posts by average views,
    likes, comments, shares, and engagement rate
- App: a new "Sentiment" tab with a chart of positive vs negative per post type, and a table
  of the most negative posts with their reasons.

## Phase 3 - Soft delete and archive

Goal: deleted data is not lost, so we can still analyze it.

- Add new archive tables, `posts_archive` and `comments_archive`, with the same columns
  plus `deleted_at`.
- Triggers `BEFORE DELETE` on `posts` and `comments` that copy the row into its archive.
  Because posts use `ON DELETE CASCADE`, check that a post's comments are archived too.
  (In MySQL, cascaded deletes do not fire triggers on the child table, so the posts trigger
  must copy that post's comments itself.)
- Queries: how many posts were deleted each month, and the average engagement of deleted
  vs kept posts.
- App: in Manage data, after a post is deleted, show it in a new "Archive" tab.

## Phase 4 - A simple feed algorithm

Goal: decide which posts each user sees.

- Procedure `GetFeed(IN p_user_id INT, IN p_limit INT)` that gives each post a score:
  - +10 if the user follows the post's author
  - +5 for each of the post's hashtags that the user has liked before
  - + the post's engagement, divided by a number so it does not take over
  - minus points for older posts
  - never the user's own posts, and never posts that are already deleted
- Return post_id, author, content, score, and a short "why" text (for example "you follow alex_moves").
- App: a "Feed" tab where I type a user ID and see their top 10 posts and why.
- Explain the formula in a comment, so we can present it.

## Phase 5 - Import real data (optional)

Goal: be ready to use real data instead of typing it in.

- Script `tools/import_csv.py` that loads CSV files (users, posts, comments) into the tables,
  checks the columns, and skips bad rows with a clear message.
- Add a short guide in the README: get data only from official APIs (for example a Facebook
  page that we manage), a page's own export, or public datasets (for example Kaggle).
  **Do not scrape** social media sites, because it usually breaks their terms of use.

## Phase 6 - Sign-in (optional, last)

- Add a `password_hash` column to `users` in `5_Future_Work.sql` (`ALTER TABLE`), and a login
  page in the app (hash with `bcrypt`, never store plain passwords).
- After login, users can only edit or delete their own posts.

## When everything is done

- Update the README: what is new, how to run file 5, and how to use the new tabs.
- Write `docs/FUTURE_WORK_RESULTS.md` with each new query and its result, so I can add them
  to the report later.
- Make one commit per phase, with a clear message.
