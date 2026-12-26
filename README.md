# My free remote job board

A script that runs by itself every morning on GitHub (free), collects fresh remote jobs from free public feeds and from the hiring pages of companies you choose, throws out the ones that look like scams or are closed to people in Nigeria, and builds a board page you can open on your phone. It costs nothing and needs no coding.

## Why GitHub

It is the one free place that can both host a web page and run a script on a timer, with no credit card and nothing to keep running. Your board is a normal web address you can bookmark, and "Add to Home screen" on your phone makes it open like an app.

## Set it up (about 15 minutes, once)

1. Make a free account at github.com.
2. Press **+**, **New repository**. Name it `job-board`. Choose **Public** (free web pages need it, so keep private details out of the files). Leave everything else empty. Press **Create**.
3. Press **uploading an existing file** and drag in everything from this folder (unzip it first). If the hidden `.github` folder did not go up, do this instead: **Add file, Create new file**, type `.github/workflows/daily.yml` as the name (typing the slashes makes the folders) and paste in the contents of that file from this kit.
4. Turn on the page: **Settings, Pages**. Source: *Deploy from a branch*. Branch: `main`, folder: `/docs`. Save.
5. Let the robot save results: **Settings, Actions, General, Workflow permissions**: *Read and write permissions*. Save.
6. Run it: **Actions** tab, **Daily job board**, **Run workflow**. In about a minute your board is live at `https://YOUR-USERNAME.github.io/job-board/`. Bookmark it, and on your phone choose "Add to Home screen".
7. To get the email alert: at the top of the repository press **Watch, All activity**.

After that it refreshes by itself at 07:00 and 16:00 Nigerian time. If a run ever fails, GitHub emails you.

If you get stuck on any step, copy the words on your screen into the chat and I will tell you what to press.

## What it does

| Feature | What you get |
|---|---|
| Free sources only | Remotive, Remote OK, We Work Remotely, Arbeitnow (Germany and Netherlands), Jobicy, Himalayas, plus the hiring systems of the companies you list (Greenhouse, Lever, Ashby, Workable). |
| Refresh | Runs twice a day, free. Each job is announced once, so you never get the same alert twice. |
| Freshness | Only jobs posted in the last 7 days. Change `max_age_days`. Each card says how old it is, and brand-new ones are tagged. |
| Credibility | Jobs from a company's own hiring system are tagged "Employer's own site". Anything asking for money, a Telegram or WhatsApp chat, a personal email address or "easy money" is removed and listed under Tools so you can see what was blocked. |
| Open to Nigeria | Cards are tagged "Looks open to Nigeria" (says worldwide, Africa, EMEA or Nigeria) or "Check location". Roles limited to the US, UK, Canada, EU or other places are hidden. |
| Junior-friendly | Senior, lead, manager and automation-engineer titles are dropped. |
| Match score | Each job shows how many of your skills appear in it, with the matching words, and the best matches come first. Edit `skills` in `config.json`. |
| Closed detection | If a company takes a job off its hiring page, the board tells you, and moves it out of your active list. |
| Tracker | Mark jobs Saved, Applied, Replied, Interviewing, Offer, Rejected, Restricted or Closed. A daily goal ring, a streak, a follow-up list after 5 days of silence, and a form for jobs you found somewhere else. |
| Cold email drafts | Each job has a ready draft built from your own experience in `config.json`, with a copy button and an "I sent it" button that logs it. |
| Email alert | When new jobs appear, GitHub opens an issue and emails you the list. Turn on notifications for the repository (Watch, All activity). |
| Phone alert (optional) | Install the free **ntfy** app, subscribe to a private topic name you invent, then add that name as a repository secret called `NTFY_TOPIC` (Settings, Secrets and variables, Actions). You get a push message each morning. |
| Resume check | On the Tools page: paste your resume and a job description to see which key words you are missing, so you add only what is true. |
| Find a person | Each job has a Careers page link and a Find a recruiter link (a LinkedIn search for that company) for cold emails. |
| Resume version | Note which resume you sent to each application, in the Tracker. |
| Phone app | Add the page to your home screen and it opens full screen. |
| Backups | Download your tracker as CSV or a backup file from the Tracker page, and restore it on another device. |

## Make it yours

Edit `config.json` on GitHub (the pencil icon).

* `companies`: add the board name of any company you want watched. It is the last part of its jobs link, for example `boards.greenhouse.io/gitlab` gives `gitlab`, `jobs.lever.co/acme` gives `acme`, `jobs.ashbyhq.com/acme` gives `acme`, `apply.workable.com/acme` gives `acme`. A wrong name is harmless: it shows up under "Sources with problems" on the Tools page.
* `titles_include` and `titles_exclude`: the job titles you want and don't want.
* `eligible_terms`: words that mean a role is open to you. `non_eligible_locations`: places that mean it isn't.
* `blocked_companies`: names to hide forever.
* `profile.pitch`: the sentences used in the email drafts. Rewrite them in your own voice.

## Things to know

* Feeds share jobs for free, so please keep the credit links in the page footer. Remotive asks that you don't fetch more than a few times a day, and this runs once.
* The board shows only what the feeds publish. LinkedIn, Indeed, Wellfound and Hiring Cafe don't offer free feeds, so keep using them directly and log what you find in the Tracker.
* A new feed can change its format. If a source goes quiet, Tools shows the error and the rest keeps working.
* GitHub pauses scheduled runs in a repository that has had no activity for 60 days. The daily save counts as activity, but if it ever stops, open the Actions tab and press **Enable workflow**.
* Your tracker is saved in the browser you use. Download a backup now and then.

## Check it works without the internet

`python3 tests/test_offline.py` runs the filters, the scam screen and closed detection on made-up jobs.
