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

If the app's database already works, `Setup.bat` does not change it.

### Already have the database?

Setup does not change a database that already works. To add the new features and keep your data, open `sql/5_Future_Work.sql` in MySQL Workbench as root and run it. You can run it again safely.

## Open the app

Double-click `Start App.bat`. Keep the black window open while you use the app, and close it to stop.

After a new setup, the dashboard shows **100 users, 400 posts and 3,849 interactions**. The report says 3,703, because file 5 was written later and adds 146 negative comments.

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
2. Open PowerShell in the app folder and run:

   ```powershell
   notepad gemini_key.txt
   ```

3. Click **Yes**, paste only the key, and save. The file name must be exactly `gemini_key.txt`.

> [!CAUTION]
> Never share your key or upload `gemini_key.txt`. The `.gitignore` file stops Git from uploading it.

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
   3. `sql/3_DQL.sql` (optional: the queries in the report. Run it before file 5 to get the same results)
   4. `sql/5_Future_Work.sql`
   5. `sql/readonly_user.sql`
   6. `sql/app_user.sql`

   `sql/4_DML.sql` is optional too. It changes the sample data, so run it last.
2. In PowerShell, inside the app folder, run:

   ```powershell
   python -m pip install -r requirements.txt
   python -m streamlit run app.py --server.address localhost
   ```

3. For the local AI, install [Ollama](https://ollama.com/download) and run `ollama pull qwen2.5-coder:7b`.

## Import your own data

`tools/import_csv.py` loads users, posts and comments from CSV files. Try it with the example files first. In PowerShell, inside the app folder:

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

**Do not scrape** social media sites. It usually breaks their terms of use. Replace real names with names such as `user_1`, and do not upload private data.

## Files

| File | What it does |
|---|---|
| `app.py` | Main program: settings, database, Manage data and AI pages |
| `modern.py` | Dashboard design and queries |
| `future.py` | Sentiment page, Feed page and Archive tab |
| `sql/1_DDL.sql` | Creates the 8 tables and the sample data |
| `sql/2_View_Procedure_Function_Trigger.sql` | Creates the views, procedures, functions and triggers |
| `sql/3_DQL.sql` | Analysis queries 1-10 |
| `sql/4_DML.sql` | Insert, update and delete examples |
| `sql/5_Future_Work.sql` | Future work: post views, engagement rate, sentiment, the archive of deleted posts and the feed |
| `tools/` | Scripts that made the sample data in file 5, and `import_csv.py`. The app does not need them |
| `sql/readonly_user.sql` | Creates the read-only account |
| `sql/app_user.sql` | Creates the account that can change data |
| `Setup.bat` | Sets everything up the first time |
| `Start App.bat` | Opens the app |
| `requirements.txt` | Python packages |
| `docs/Web_App_Build_Guide.docx` | How the app was built |
| `docs/FUTURE_WORK_RESULTS.md` | The future work queries and their results |

## Fix a problem

| Problem | What to do |
|---|---|
| Database error | Open **Services** in Windows and start **MySQL80** |
| AI cannot connect | Open **Ollama** from the Start menu |
| "The app is not set up yet" | Run `Setup.bat` again |
| Gemini is not used | Check the file name `gemini_key.txt`, and read the reason under the answer |
| Colours look wrong the first time | Close the app and start it again |
| Ollama is too slow | Use Gemini, or switch to the smaller model (below) |

To switch to the smaller Ollama model:

```powershell
ollama pull qwen2.5-coder:3b
ollama rm qwen2.5-coder:7b
```

## Passwords

The passwords in `app.py`, `Setup.bat` and the SQL files are for two local accounts that only work on the same computer. Do not use them anywhere else.
