# Climbing Coach

A personal dashboard for indoor bouldering and route climbing, with Claude as your coach.

- **You** log sessions, add comments and set goals in the dashboard.
- **Claude** reads them, makes your training plan and adjusts it with you.
- **The dashboard** shows your plan, grade pyramid, training load and progress towards your goals.

It runs on your own computer and works for one person or several.

![Progress screen with a grade pyramid and goal lines](docs/images/progress.png)

*All screenshots show invented people.*

> **Sharing this with someone?** Share it through git, never by copying your folder. Your folder contains `data/`, with your training and health notes. Git leaves that out.

## What you need

- A Mac, Windows or Linux computer
- The Claude desktop app, with a plan that lets Claude work in a folder on your computer (Cowork or Code)
- About 20 minutes for the first setup

You do not need to know how to program.

## Install

1. **Get the files.** On the project's GitHub page, choose **Code > Download ZIP** and unpack it somewhere permanent, such as your Documents folder. If you use git, clone it instead; updating is then easier.
2. **Install `uv`**, the small program that starts the dashboard.
   - Mac or Linux: open Terminal, paste this line and press Enter:
     ```
     curl -LsSf https://astral.sh/uv/install.sh | sh
     ```
   - Windows: open PowerShell, paste this line and press Enter:
     ```
     powershell -ExecutionPolicy ByPass -c "irm https://astral.sh/uv/install.ps1 | iex"
     ```
   Close that window afterwards.

## Start the dashboard

- **Mac:** double-click `start.command` in the folder.
- **Windows or Linux:** open a terminal in the folder and run:
  ```
  uv run --no-dev streamlit run app/main.py
  ```

The first start downloads what it needs and takes a minute or two. The dashboard then opens in your browser. If it asks for an email address, press Enter to skip it.

Keep the terminal window open while you use the dashboard. Close it to stop.

## Set up, once

1. **Create your profile.** Fill in which days you can train, what equipment you have, and the most climbing sessions and the most finger and strength sessions you want per week. The coach will not plan beyond these. Yoga, mobility and easy recovery are unlimited and do not count towards either. Describe injuries and preferences under *About you*.
2. **Add others** under **Settings > Add a climber**. Switch between people at the top of the screen.
3. **Add your gym's colours** under **Settings > Gyms and colours**, if your gym grades by colour.
4. **Enter what you have climbed** under **Update pyramid**. Boulders and routes have separate pyramids, each with its own tab. Routes means toprope and lead together. Fill in how many climbs you sent per grade in the past year; a good estimate is fine. TopLogger users can try the import there.
5. **Set one or two goals** under **Goals**.

## Connect Claude

Claude must be able to open and change files in this folder. An ordinary chat with uploaded files will not work, because Claude then only sees copies.

1. Open the Claude desktop app and go to **Cowork** or **Code**.
2. Choose this whole folder, the one containing `start.command`, as the folder to work in. In Cowork you can create a project for it. Adding only `CLAUDE.md` or other separate files to the project is not enough.
3. If there is a place for project instructions, paste this:
   > Read CLAUDE.md in this folder before you answer, and follow it. You are my climbing coach.
4. Start with: **"Let's get started. I'm [your name]."**

Claude asks for permission before it changes files. When you agree on a plan, it appears in the dashboard within seconds.

## A normal week

![Plan screen showing one week](docs/images/plan.png)

1. **Before training:** open **Today** to see your next session. Click an exercise for instructions and easier or harder versions.
2. **After training:** open **Log session**. It is filled in from the plan. Adjust what was different, add your climbs, rate the effort and write how it went. Report pain, even when it is mild.
3. **At the end of the week:** tell Claude **"Weekly review, this is [your name]"**. Claude compares plan and reality, responds to your comments and proposes changes.
4. **Agree or disagree.** Claude changes your plan only after your yes. The Plan screen shows what changed and why.

Your comments matter most. "Last set felt heavy, left ring finger a bit stiff" helps the coach far more than "ok".

## Moving sessions

![Calendar with sessions on different days](docs/images/calendar.png)

Open **Calendar** and drag a session to the day that suits you. The whole dashboard follows. Above each week you see how many climbing and strength sessions it holds compared with your maximum.

- If a move leaves too little rest for your fingers, or makes a week too full, you see a warning below the calendar. You decide what to do with it.
- A session you do together moves for both of you.
- **Undo last move** and **Back to the coach's date** put things back. **Move without dragging** lets you pick a date instead.
- For bigger changes, paste the text under *Tell the coach* into Claude. It can then adjust the sessions around it.

Click a session to see its exercises with sets, weights and instructions. For a session you have logged, you also see what you did.

## Benchmark tests

When there are no recent results, the coach plans a short test session at the start of a block, and the same tests again at the end. Log that session as usual: the Log screen shows a field for each result, and the numbers go to **Progress > Benchmarks**.

Then tell Claude **"My benchmark results are in"**. Claude proposes how to adjust the rest of the block. The tests help decide what to work on; they do not tell you which grade you can climb. Skip maximal finger tests if you have a finger, elbow or shoulder complaint.

If you train fingers with a lifting edge, tick **Pickup edge** under **Settings**, and **Tindeq force sensor** if you have one. The coach then uses those instead of a hangboard.

## Things to ask the coach

- "Make me a training block for the next five weeks."
- "I only have 45 minutes tonight. What should I keep?"
- "My elbow has been sore since Tuesday."
- "I'm on holiday for two weeks from Saturday."
- "Plan a session Bo and I can do together on Saturday."
- "Am I on track for my 6C goal?"
- "I find the hangboard boring. What else could work?"
- "My plan feels repetitive. Vary it, and explain what should stay the same."

The coach works from [a training guide](docs/TRAINING_GUIDE.md), based on climbing research, general training research and the public advice of well-known coaches. You can read it, and change it if you want another approach.

## Reading the charts

- **Boulders** and **Routes** have their own pyramid, highest grade and goals. They are never added together.
- When you log a session, enter boulders and routes on their own tabs, also when you did both.
- A **solid line** is your own goal, a **dashed line** is a goal from the coach. The **diamond** marks the deadline.
- The **dotted line** extends your trend so far. It is not a prediction, and it appears only when there is enough data.
- A **shaded area** covers totals you entered by hand, because the exact dates are not known.
- A **?** in the training load chart marks a week that was not fully logged. It counts as unknown, not as rest.

## Not used it for a while?

Open **Update pyramid** and choose **Boulders** or **Routes**. Each starts from your last log of that kind. Enter what you climbed since then and save. The app stores the difference, so your earlier logs stay intact, and you can undo it under *Earlier changes*. Under *How did you train in this period?* you can tell the coach roughly what you did. Then ask for a new plan.

## Importing from TopLogger

TopLogger has no official export. The import uses the connection behind its website, so it may stop working at any time. Steps are on the screen under **Update pyramid > Import from TopLogger**.

- Each person uses their own account.
- The login text gives access to your account. Paste it only in the dashboard, never in a chat. The app does not save it.
- You see a preview before anything is saved. If the numbers look wrong, enter your pyramid by hand.

## Your privacy

- All data stays in the `data` folder on your computer. The dashboard can only be opened from that computer.
- **What the coach reads is sent to Claude**, including comments, injuries and pain scores. Leave out anything you do not want to share.
- Anyone who uses your computer account can open everyone's data. There are no passwords.

## About injuries

The dashboard warns about fast increases in training, too little rest for your fingers, and recurring pain. These are cautious rules of thumb, not medical advice. Claude is not a doctor. With sharp, swollen or lasting pain, stop and see a physiotherapist.

## Backups and updates

- **Backup:** copy the `data` folder to a safe place now and then, or make sure your normal computer backup includes it.
- **Update with git:** run `git pull` in the folder.
- **Update with a ZIP:** unpack the new version next to the old one, then copy your `data` folder into it.

After an update, ask Claude: "Add the exercises and tests from `templates/` that are missing in `data/shared/`." Your own list is never overwritten.

## Problems

| Problem | What to do |
|---|---|
| Mac refuses to open `start.command` | Open **System Settings > Privacy & Security**, scroll down and choose **Open Anyway**. Or open Terminal, type `bash ` with a space, drag the file into the window and press Enter. |
| "uv is not installed" | Repeat step 2 of *Install*, then open a new window. |
| The browser does not open | Go to `http://localhost:8501`. |
| Claude says there is no climber data | Ask: "Run `ls -R data` in this folder. What do you see?" If it lists your name, tell it to continue. If it cannot find `data`, connect the whole folder, the one containing `start.command`, and start a new conversation. |
| Claude's plan does not appear | Check that Claude works in this exact folder, not on uploaded copies. Ask: "Which files did you change?" |
| "Problem(s) in the data files" | Ask Claude: "Run validate.py and fix the errors." Until then you see the last valid version. |
| You opened a file in Excel and now it has errors | Excel may change dates and separators. Restore the file from a backup, and change data in the dashboard. |
| You logged something wrong | **Log session**, then pick the entry starting with *Change*. |

Want to change the software? See [docs/DEVELOPMENT.md](docs/DEVELOPMENT.md).
