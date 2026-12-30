SOCIAL MEDIA APP - HOW TO RUN (Windows)

BEFORE YOU START
  Install MySQL Server 8 and remember your root password.
  Setup.bat installs everything else.

FIRST TIME
  1. Right-click the zip file and choose Extract All.
  2. Open the extracted folder and double-click Setup.bat.
     If Windows shows a blue warning: More info > Run anyway.
  3. Follow the questions on the screen:
       - Type YES to create the database.
         WARNING: this deletes any social_media database you already have.
         It also makes an empty database for YouTube data. See README.md.
       - Type your MySQL root password.
       - Type Y if you want the AI assistant, or press Enter to skip it.
       - Type C or D to choose the drive for the AI. It needs about 10 GB.

EVERY TIME
  Double-click Start App.bat. The app opens in your browser.
  Keep the black window open. Close it to stop the app.
  If the colours look wrong the first time, close the window and start it again.

GEMINI (OPTIONAL, MUCH FASTER AI)
  1. Get your own key at https://aistudio.google.com/apikey
  2. In this folder, make a text file named .env
  3. Write GEMINI_API_KEY=your_key in it, with your own key, and save.
  The app then uses Gemini first, and Ollama if Gemini does not work.
  To choose the AI yourself, use the "Which AI?" switch on the AI page.
  NEVER share your key or send .env to anyone.
  Gemini needs internet. Your questions and the results go to Google,
  so do not use it with real people's information.

CHECK
  The dashboard should show 100 users, 400 posts and 3,849 interactions.

PROBLEMS
  Database error:        open Services in Windows and start MySQL.
  AI cannot connect:     open Ollama from the Start menu.
  "Not set up yet":      run Setup.bat again. It is safe: it does not
                         rebuild a database that already works.

  AI is too slow:        use the smaller model. In PowerShell run:
                           ollama pull qwen2.5-coder:3b
                           ollama rm qwen2.5-coder:7b
                         The app then uses it automatically.

The AI can make mistakes. Read the SQL before you click Confirm and run.
