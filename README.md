# Social Media Data Analysis App

A web app for exploring and managing a MySQL social media database. It runs on your own Windows laptop and opens in your browser.

Built for the Database Analysis and Design course, class DS-G3. All the data is made up.

## What it does

| Page | What you can do |
|---|---|
| **Dashboard** | See totals, charts and the top users |
| **Sentiment** | See positive and negative comments, the reasons, and the most negative posts |
| **Feed** | Type a user ID to see the 10 best posts for that user, and why |
| **Manage data** | Add users, posts and follows, edit or delete posts, view user statistics, and see deleted posts in the archive |
| **AI assistant** | Ask questions in English, or ask for a change and confirm it |

**Built with:** Python, Streamlit, MySQL 8, Altair, and Google Gemini or Ollama for the AI.

## Before you start

- Windows 10 or 11
- [MySQL Server 8](https://dev.mysql.com/downloads/installer/). Remember the root password you choose.
- About 10 GB of free space, only if you want the local AI (Ollama)

`Setup.bat` installs Python and the packages if they are missing.

## Set it up (first time only)

> [!WARNING]
> Setup deletes any database named `social_media` that you already have, then builds a new one. It asks you to type `YES` first.

1. On GitHub, click **Code > Download ZIP**. Right-click the zip and choose **Extract All**.
2. Double-click `Setup.bat`. If Windows shows a blue warning, click **More info > Run anyway**.
3. Answer the questions:
   - Type `YES` to create the database.
   - Type your MySQL root password. Nothing shows while you type.
   - Type `Y` to set up the local AI, or press Enter to skip it.
   - Type `C` or `D` to choose the drive for the AI.
4. Wait for "Setup finished".

If the app's database already works, `Setup.bat` does not change it. If only the YouTube database is missing or older, it asks to add it and keeps your data.

### Already have the database?

Setup does not change a database that already works. If a page says that your database is an older version, run `sql/1_DDL.sql` and then `sql/2_View_Procedure_Function_Trigger.sql` in MySQL Workbench as root. This deletes your changes and builds the sample data again.

## Open the app

Double-click `Start App.bat`. Keep the black window open while you use the app, and close it to stop.

After a new setup, the dashboard shows **100 users, 400 posts and 3,849 interactions**. The report says 3,703, because 146 negative comments were added later. The report's original SQL files are in Git, in commit `c7bfd8b`.

## Choose the AI

Use the **Which AI?** switch at the top of the AI assistant page:

- **Automatic:** uses Gemini if you add a key. Without a key, or if Gemini fails, it uses Ollama.
- **Gemini (online):** uses only the Gemini model you choose from the list.
- **Ollama (local):** uses only the Ollama model you choose. The list shows the models installed on your laptop.

The label under each answer shows which AI was used.

| | Gemini | Ollama |
|---|---|---|
| **Runs** | Online, by Google | On your laptop |
| **Speed in our tests** | About 3 to 7 seconds | About 15 to 85 seconds |
| **Needs** | Internet and a key | About 10 GB of space, 16 GB of RAM is best |
| **Privacy** | Questions and results go to Google | Everything stays on your laptop |

### Add a Gemini key

1. Get your own key from [Google AI Studio](https://aistudio.google.com/apikey).
2. Open PowerShell in the main folder and run:

   ```powershell
   notepad .env
   ```

3. Click **Yes**, add this line with your key after the `=`, and save. The file name must be exactly `.env`:

   ```
   GEMINI_API_KEY=your_key
   ```

   `.env.example` shows every key the app can use. An old `gemini_key.txt` file still works too.

> [!CAUTION]
> Never share your key or upload `.env`. The `.gitignore` file stops Git from uploading it.

### Questions to try

- Who has the most followers, and how many?
- How many users and posts are there in each country?
- Who made the most interactions in each country?

The AI can make mistakes, even when there is no error. Read the SQL before you click **Confirm and run**.

## How changes are kept safe

- Questions run with a read-only database account.
- Only one `INSERT`, `UPDATE` or `DELETE` is allowed at a time. `UPDATE` and `DELETE` need a `WHERE`.
- MySQL checks each change before the **Confirm and run** button appears.
- Nothing changes until you click it.

## Set it up by hand

1. In MySQL Workbench, log in as root and run these files in order:
   1. `sql/1_DDL.sql` (deletes and rebuilds the `social_media` database)
   2. `sql/2_View_Procedure_Function_Trigger.sql`
   3. `sql/3_DQL.sql` (optional: the analysis queries)
   4. `sql/accounts.sql`

   `sql/4_DML.sql` is optional too. It changes the sample data, so run it last. `sql/5_Full_Project.sql` has files 1-4 in one file.
2. In PowerShell, inside the main folder, run:

   ```powershell
   python -m pip install -r requirements.txt
   python -m streamlit run app/app.py --server.address localhost
   ```

3. For the local AI, install [Ollama](https://ollama.com/download) and run `ollama pull qwen2.5-coder:7b`.

## Import your own data

`tools/import_csv.py` loads users, posts and comments from CSV files. Try it with the example files first. In PowerShell, inside the main folder:

```powershell
python tools/import_csv.py tools/example_csv          # only checks, saves nothing
python tools/import_csv.py tools/example_csv --save   # saves the good rows
```

The example files have some bad rows on purpose, so you can see how they are skipped. To use other data, make a folder named `my_data` with the same 3 files and column names, then use `my_data` in place of `tools/example_csv`. Git does not upload that folder.

Imported rows change the totals and the query results. Back up the database first in MySQL Workbench (**Server > Data Export**).

**Where to get data**

- A public dataset, for example from [Kaggle](https://www.kaggle.com/datasets). Read its licence, and rename the columns to match.
- Your own posts, using the "download your information" option of the site.
- The official API, for a Facebook page that you manage.

- YouTube, with its official API (see below).

**Do not scrape** social media sites. It usually breaks their terms of use. Replace real names with names such as `user_1`, and do not upload private data.

## Use real YouTube data

This downloads the newest videos and comments of one public channel. It goes into a second database, `social_media_real`, so the sample data and the report's results do not change.

1. **Get a free key.** In [Google Cloud Console](https://console.cloud.google.com/), create a project, turn on **YouTube Data API v3**, then choose **Credentials > Create credentials > API key**.
2. **Save the key.** Run `notepad .env` in the main folder, add the line `YOUTUBE_API_KEY=your_key`, and save. Git does not upload this file. Never share it.
3. **Make the database.** `Setup.bat` does this. If you skipped it, run `Setup.bat` again, or run `sql/6_YouTube_Data.sql` in MySQL Workbench as root.
4. **Download and save.** The easy way: in the app, choose **YouTube (real)** in the **Data** list, open **Get a YouTube channel or video**, paste the channel's name or link, or a link to one video, and click **Download**. It also offers step 5. `Get YouTube Channel.bat` does the same without the app. Or do it by hand. Use the @name from the channel's page, but type it without the @ (PowerShell does not accept it):

   ```powershell
   python tools/get_youtube.py ChannelName
   python tools/import_csv.py my_data/youtube --real --replace --save
   ```

5. **Label the comments with Gemini** (best for Khmer or mixed comments). It needs `GEMINI_API_KEY` in `.env`, and sends the comment texts to Google without usernames:

   ```powershell
   python tools/label_gemini.py
   ```

   If it stops because of the free limit, run it again later and it continues. Run it again after every import too: finished labels are kept, so it is fast.
6. In the app, choose **YouTube (real)** in the **Data** list in the sidebar.

- A link to one video (`watch?v=`, `youtu.be` or `shorts`) gets only that video. Choose **Keep them** to add it to the videos you have. In PowerShell, put quotes around the link.
- For a channel, it gets the newest 15 Shorts and the newest 15 normal videos. To get other videos, fill in **Posted from** and **Posted to** and choose how many of each type (up to 50), or add `--from 2026-12-01 --to 2026-12-31 --videos 50` in PowerShell. The dates are when the video was posted, in Cambodia time. Views and likes are always today's totals. Live streams are not included. YouTube does not document how to tell Shorts apart, so if that stops working, the newest 15 uploads are used and their type is "Unknown". If your real database is older than this feature, run `sql/6_YouTube_Data.sql` again (it keeps the data).
- The YouTube page also compares videos by length and shows common words in titles. The lengths are saved when you download, so channels from before need a new download.
- **Compare channels** shows the subscribers of each channel, and the views for every 100 subscribers. YouTube gives only the total, rounded for big channels. It does not say who subscribed, or which video they came from. Older YouTube databases need `Setup.bat` and a new download first.
- **Channel growth** compares the same channel on different days. Every download saves that day's subscribers, views and number of videos. To save only these numbers, click **Save today's numbers** or run `python tools/update_channels.py`, for example once a week. YouTube does not give old numbers, so the history starts on your first download. Only the last 30 days are kept. **Delete all YouTube data**, **Delete them** and `Get YouTube Channel.bat` keep the history: download the channel again to see it.
- **What in the video goes with positive or negative comments?** compares the comments by video type, length, day posted, title words and topic. It shows a link, not the cause, and groups with few videos can be luck.
- **Topic** needs `GEMINI_API_KEY`. Click **Find topics with Gemini** and it chooses a topic from each title. Only the titles are sent to Google. `python tools/label_topics.py` does the same. If your YouTube database is older than this feature, run `Setup.bat` or `sql/6_YouTube_Data.sql` again first (it keeps the data).
- In the app, choose **Keep them** to add a channel to the ones you have, or **Delete them** to start again. `Get YouTube Channel.bat` always replaces. By hand, leave out `--replace` to keep the old channels.
- Use the **Show** list on the YouTube and Sentiment pages to see one channel. **Delete all YouTube data** empties the real database, but not the sample data, the CSV files, the Gemini labels or the channel growth history. Gemini labels stay in `my_data/youtube/labels.csv`, so if you download a channel again, only its new comments are sent to Google.
- Commenters get made-up names such as `yt_3fa91c02be`. Comment texts are kept, so do not share the files or show private details.
- YouTube's rules do not let you keep API data longer than 30 days without updating it. Run step 4 again to replace it, or delete it with `DROP DATABASE social_media_real;` and delete the folder `my_data/youtube`.
- Without step 5, the labels come from the English word lists in `tools/sentiment_words.py`, so comments in other languages are mostly labelled neutral.
- Gemini chooses a reason for every comment from the lists in `REASONS` in `tools/label_gemini.py`. Change it to suit your channel, delete `my_data/youtube/labels.csv`, and run step 5 again.

## Test the app

After you change the code or the SQL, run this in PowerShell, inside the main folder:

```powershell
python tests/test_app.py
```

It takes about 10 seconds. `OK` at the end means that every test passed. `FAIL` or `ERROR` shows which test found a problem. The tests need no internet or key, and they undo their changes to the data. If MySQL is not running, the database tests are skipped, and the end says `OK (skipped=...)`.

## Files

| File | What it does |
|---|---|
| `app/app.py` | Main program: settings, database, and the Sentiment, Feed, Manage data and AI pages |
| `app/modern.py` | Dashboard design and queries |
| `app/real.py` | YouTube page |
| `app/keys.py` | Reads the API keys from `.env` |
| `.env.example` | Shows which keys you can add. Copy it to `.env` |
| `sql/1_DDL.sql` | Creates the 12 tables and the sample data |
| `sql/2_View_Procedure_Function_Trigger.sql` | Creates the views, procedures, functions and triggers |
| `sql/3_DQL.sql` | Analysis queries 1-19 |
| `sql/4_DML.sql` | Insert, update and delete examples |
| `sql/6_YouTube_Data.sql` | Creates the second database, for real YouTube data |
| `sql/5_Full_Project.sql` | Files 1-4 in one file. If you change one of them, change this file too |
| `tools/import_csv.py` | Loads CSV files into the database |
| `tools/get_youtube.py` | Downloads the videos and comments of a YouTube channel |
| `tools/update_channels.py` | Saves today's subscribers, views and number of videos of each channel |
| `tools/label_gemini.py` | Labels the YouTube comments with Gemini |
| `tools/label_topics.py` | Gives each YouTube video a topic with Gemini |
| `tools/sentiment_words.py` | Word lists for simple sentiment labels |
| `tools/example_csv/` | Example files for the import |
| `sql/accounts.sql` | Creates the 2 accounts: one can only read, one can change data |
| `tests/test_app.py` | Automatic tests |
| `Setup.bat` | Sets everything up the first time |
| `Start App.bat` | Opens the app |
| `Get YouTube Channel.bat` | Downloads a YouTube channel and saves it in the database |
| `requirements.txt` | Python packages |
| `docs/Web_App_Build_Guide.docx` | How the app was built |
| `docs/FUTURE_WORK_RESULTS.md` | The future work queries and their results |
| `docs/YouTube_ERD.png` | ERD of the YouTube database |
| `docs/YouTube_RS.png` | Relational schema of the YouTube database |
| `docs/PLAN_Future_Work.md` | The plan for the future work |

## Fix a problem

| Problem | What to do |
|---|---|
| Database error | Open **Services** in Windows and start **MySQL80** |
| AI cannot connect | Open **Ollama** from the Start menu |
| "The app is not set up yet" | Run `Setup.bat` again |
| Setup cannot find MySQL | Paste the folder that has `mysql.exe`, for example `D:\MySQL\MySQL Server 8.0\bin`. XAMPP uses MariaDB, so it does not work: install MySQL Server 8 |
| Gemini is not used | Check the line `GEMINI_API_KEY=` in the file `.env`, and read the reason under the answer |
| Colours look wrong the first time | Close the app and start it again |
| Ollama is too slow | Use Gemini, or switch to the smaller model (below) |

To switch to the smaller Ollama model:

```powershell
ollama pull qwen2.5-coder:3b
ollama rm qwen2.5-coder:7b
```

## Passwords

The passwords in `app/app.py`, `Setup.bat` and the SQL files are for two local accounts that only work on the same computer. Do not use them anywhere else.
