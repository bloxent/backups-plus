# Changelog

## 1.1.1

- Byteprint is called Bloxent now, and its command `byp` is `blx`. Only the name changes: your settings and your data stay as they are
- The line "Bloxent by Zrzur" stands on every page of this extension and has to stay: without it the extensions of Bloxent stop until it is back. The panel goes on, and nothing is deleted or sent
- A fingerprint of its own shows that the extension is ours

## 1.1.0

- Two new kinds of storage: **Google Drive** and **OneDrive**, personal or of an organisation. You sign in with a client of your own; the dialog shows the address to type in there and the steps
- With Google and with a personal OneDrive the sign-in sees only what these backups put there. Tokens lie encrypted in the panel, are renewed by themselves and never reach the browser
- A sign-in that was withdrawn, a full drive, too many questions and a folder that is gone each have a sentence of their own. Nothing is asked again and again after the sign-in is over
- Not tried with real accounts yet, only with stand-ins for Google and Microsoft made after their documentation. The README says what that means for you
- For these two the program on the node has to be 1.5.0 (page Node, with Backups ticked). An older one says so, and every other storage goes on as before

## 1.0.3

- The planner of the panel no longer waits for a node: looking through the storages, tidying files and telling a game to go on are one job of the queue
- The administrator's page names the node that lacks the program of Node, instead of speaking of "this server's node" where there is no server
- The dialogs no longer make the whole panel slow to update

## 1.0.2

- Clicks in other extensions no longer use up the number of requests allowed here
- Each tab has its own address: the browser's back button goes one tab back, and a reload stays where one was.
- A backup you look into and its folders are steps too: the browser's back button goes one folder up and then to the list instead of leaving the page.
- Every page of the panel starts faster: the addresses of Backups are only read when somebody asks for them

## 1.0.1

- A backup that is tried again says so, with the reason and which attempt it is

## 1.0.0

- First version: encrypted backups that only store what changed, plans, rules, restore of files, folders, everything and databases, storages on the node, S3 and SFTP, a second storage, checks with a trial, an overview and mails
- Backups with something missing are "incomplete" and never count as good; nothing is overwritten or deleted that the safety backup does not hold without asking; new rules show what they delete, ask and wait until the next morning; every node has a folder and a key of its own; databases are encrypted before they reach the server's folder
- With Zrzur Bot, people get what happens to their backups in Zrzur, and the administrator can send it to a channel
- The minute's work starts nothing while nothing is due; a missing table or column is said once and never stops the panel
- A storage that answers slowly is tried again for up to fifteen minutes before it is called wrong; when a storage is gone, cannot be reached or has other keys, the second storage takes the backup
- Servers with tens of thousands of files in one folder do not fill the memory of the panel's queue
- Work in the background no longer lets the memory of the panel's queue grow from hour to hour
