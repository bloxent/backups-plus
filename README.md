# Backups

Backups people can rely on: encrypted, small, checked, and quick to bring back.

Made by [Zrzur](https://zrzur.com), part of [Bloxent](https://github.com/bloxent): extensions and a new look for Pterodactyl v2.

![The backups of a server](art/page.webp)

## What you get

On every server a page that says at a glance when the last good backup was, where it lies and how large it is. From there people can

- make a backup now, with a note
- plan them: every few hours, every day, every week, in their own time zone
- say what stays in plain words ("the last 7 days, 4 weeks, 6 months") and see beforehand which backups would stay and which would go. New rules delete nothing at once: they show the list, ask, and act early the next morning
- look inside a backup like in a file manager and bring back single files, folders or everything: beside the files of now, over them, only where
  the file of now is older, or exactly as it was. A safety backup is made first, so bringing back can be undone.
  When it does not hold every file that would be lost, nothing is changed: the page names the files and the person decides
- see when a backup is incomplete, and what is missing in it. Such a one is never "the last good backup", and no rule deletes a complete one for it
- bring one back on another server of theirs, download a file or a whole backup, lock one so that it never goes, compare two

For the owner of the panel, under Backups Plus in the administration

- storages: a folder on the node, S3 and everything that speaks it, SFTP, Google Drive and OneDrive. Tried from the nodes before they are saved
- which nodes and eggs save where, and a second storage where every backup is stored once more
- limits per server: number, space, how often
- a list of all servers, those without a good backup for three days first, and a mail when a backup failed twice in a row
- regular checks that backups are readable, with a trial that really brings a few files back and compares them
- backups of deleted servers, and a search that finds the old backups of a panel that is no more

Seven languages: English, Arabic, German, French, Spanish, Russian, Chinese. The entry in the menu is taken from the package by the panel, so it
stays English unless the extension Languages is installed.

## Every feature in pictures

### Make a backup now

A note says later why it was made. For Minecraft the game saves first and does not write while the files are read.

![The dialog for a backup now, with a note](art/make.webp)

### Plan backups and say what stays

Choose how often, the time and the time zone, how many days, weeks and months to keep, and what to leave out. The page says which backups stay.

![Plan and rules: every day at four, seven days, four weeks, six months](art/plan.webp)

### Look inside a backup

Open its folders and tick what you need. Nothing on the server changes yet.

![The folder builds inside a backup, with two files ticked](art/inside.webp)

### Bring files back

Beside the files of now, over them, or only where the file of now is older. To this server or another one of yours.

![The choices for bringing two files back](art/restore.webp)

### Compare two backups

See what was added, changed and removed between two of them.

![What changed between two backups](art/compare.webp)

### Delete one

Deleting asks first. A locked backup cannot be deleted.

![The question before a backup is deleted](art/delete.webp)

### See every server, as the owner of the panel

In the administration: which servers have a good backup, which need a look, and limits for each one.

![All servers of the panel and how their backups stand](art/servers.webp)

### Add a storage

A folder on the node, S3, SFTP, Google Drive or OneDrive. It is tried from the nodes before it is saved, and then its keys are shown once.

![The dialog for a new storage](art/add-storage.webp)

### Look after the storages

How much lies there, a test of the connection and a check that the backups can be read.

![A storage with its backups and the buttons to test and check](art/storages.webp)

### Tell other games to save

For eggs other than Minecraft, say what the console is told before and after a backup.

![Commands for a game before and after a backup](art/games.webp)

### In Arabic and on a phone

<img src="art/arabic.webp" width="66%" alt="The backups of a server in Arabic, from right to left"> <img src="art/phone.webp" width="26%" alt="The backups of a server on a phone">

## How this differs from the panel's own backups

The panel's own backups are left alone and go on working. Both can be used side by side.

| | The panel's own | These |
|---|---|---|
| Stored | a whole archive each time | only what changed since the last one |
| Encrypted | no | yes |
| Single files back | no | yes |
| Plan and rules | with a schedule, by number | in plain words, by days, weeks and months |
| Checked | no | regularly |
| Needs | nothing | the extension Node with its program on the node |

## Install

You need Pterodactyl v2 and the extension [Node](https://github.com/bloxent/node) with its
program on each node that is to make backups.

**In the panel.** Download the `.pteroext` file of the [newest release](https://github.com/bloxent/backups-plus/releases/latest). In the admin area open **Extensions**, press **Install**,
choose the file and tick **Enable after install**. For an update do the same with the newer file; the panel asks before it replaces the old one.

**With one press.** Our page [Bloxent](https://github.com/bloxent/bloxent#install) in the admin area lists all our extensions, installs and updates them, and goes back when
you do not like a version. You bring it into the panel once.

**With one line.** [blx](https://github.com/bloxent/bloxent) is our tool for the machine the panel runs on. It installs, updates and takes back:

    blx install https://github.com/bloxent/backups-plus

The panel's queue worker and its scheduler (cron) have to run, as Pterodactyl asks for anyway.

Then open Backups Plus in the administration and add a storage. For databases the machine of the panel needs `mariadb-dump` and `mariadb` (or
`mysqldump` and `mysql`); the panel's Docker image has them.

## Google Drive and OneDrive

**Not tried with real accounts yet.** Everything here was tested with the real restic and rclone against stand-ins for Google and Microsoft that we wrote after their public documentation. Try it with
a server you can spare, bring a backup back, and keep a second storage of another kind until you trust it. Tell us in the issues what happened, good or bad.

Nobody stands between your panel and your account: you make a client of your own there, once, and the panel uses that. The panel needs an https address with a real name.
The program on each node has to be 1.5.0 or newer, installed or updated with the command on the page Node with *Backups* ticked. Other storages go on with an older one.

**Google Drive**

1. At [console.cloud.google.com](https://console.cloud.google.com) make a project and switch on the *Google Drive API* in it.
2. Under *Google Auth Platform* fill in the name and an e-mail address, choose *External* as the audience and press *Publish app*. **As long as the app is in testing, Google ends every
   sign-in after 7 days.** The only right asked for is `drive.file`, which Google does not count as sensitive.
3. Under *Clients* create one of the type *Web application*. Its *Authorized redirect URI* is the address the dialog of the panel shows: `https://<your panel>/extensions/backups-plus/signed-in`.
4. Type the client ID and the secret into the dialog and press *Sign in with Google*.

**OneDrive**

1. At [entra.microsoft.com](https://entra.microsoft.com), *App registrations*, press *New registration*. For a personal account choose a kind that includes personal Microsoft accounts,
   for an organisation *this directory only*. The redirect URI is of the kind *Web*, with the address the dialog shows.
2. Under *Certificates & secrets* make a client secret and copy its value. It runs out on the date you choose there: type a new one into the storage before. A new sign-in is not needed for that.
3. Type the application ID and the secret into the dialog and press *Sign in with Microsoft*. For an organisation also its directory ID.

What to know:

- With Google and with a personal OneDrive the sign-in sees only what this client made itself, never your other files. In OneDrive that is the folder `Apps`. For organisations
  the panel asks for `Files.ReadWrite`, which reaches the whole OneDrive of that account, so take an account that is there for the backups only.
- For the same reason old backups are only found with **the same client**. Keep its ID and secret together with the key of the storage.
- The tokens lie encrypted in the panel's database and are renewed by the panel, also once a day when nothing is saved. The browser never gets one. A node that saves there gets the client, its secret
  and the tokens for its work. Whoever breaks into a node can then reach what the sign-in reaches, and delete it: a second storage of another kind helps.
- **Before you go back to a version older than 1.1.0** (`blx undo`), give the servers another storage. An older version knows nothing of these two: it cannot use them and only says that something went wrong. What lies there
  stays, and can be used again after the next update. All other storages go on.
- If the sign-in is withdrawn or runs out, the storage says so and is not asked again until you sign in anew. A full drive, too many questions and a folder that is gone are said, too.
- Both limit how much and how often one may ask. Google takes 750 GB a day from one account. First backups of large servers take their time; S3 and SFTP are faster.
- What is tidied away at OneDrive goes into its recycle bin first: 30 days for a personal account, 93 for an organisation, unless you empty it. Until then it counts as used space. At Google Drive it is
  gone at once.
- Removing the storage in the panel leaves backups and sign-in there. The sign-in ends in the settings of your Google or Microsoft account.
- The panel itself speaks to `oauth2.googleapis.com`, `www.googleapis.com`, `login.microsoftonline.com` and `graph.microsoft.com`, only for such a storage. The nodes reach the same services through
  [rclone](https://rclone.org), and OneDrive sends files over further addresses of Microsoft.

## The keys

Everything at a storage is encrypted. When you add one, a sheet with its keys is shown once. **Keep it somewhere else**, in a password manager for
example: when the panel is lost, only these keys open the backups. As long as the panel runs, `php artisan backups-plus:key` lists the storages and
`php artisan backups-plus:key <number>` shows the sheet again.

| On the sheet | Opens |
|---|---|
| key of this storage | everything a new panel needs for the files. The keys of the nodes are made from it |
| key of the database files | the databases inside the backups. No node ever gets it, and it is the same for all storages of a panel |
| without a panel, one line per node | the backups of this node, with plain restic |

Every node saves into a folder of its own at the storage and only gets the key of that folder. A node that was broken into cannot read what the others
saved. When a server moves, its new node gets the key of the old one for the single job that brings a backup back.

The key of node folder 2, for example, can also be made by hand:

```sh
printf 'node-2' | openssl dgst -sha256 -hmac 'the key of the storage'
```

### What the sign-in of the storage still allows

The nodes also need the access key of the S3 storage, the sign-in of the SFTP machine or that of Google Drive and OneDrive, and that is the same for all nodes of one storage. Whoever
breaks into a node cannot read the backups of the others with it, but could **delete** them. Against that:

- one storage with a bucket or user of its own for each node: add several and choose under "Nodes" which one uses it, or
- versioning or object lock at the S3 service, so that deleted files can be had back for some weeks, or snapshots of the disk on the SFTP machine, and
- a second storage somewhere else.

### Your files back without the panel

Every storage is an ordinary [restic](https://restic.net) repository, version 0.17 or newer opens it. On any Linux machine:

```sh
export RESTIC_PASSWORD='the key of the node from the sheet'

# a folder on the node (as root)
export RESTIC_REPOSITORY=/var/lib/byteprint-node/backups/backups-node-1
# or S3
export RESTIC_REPOSITORY=s3:https://s3.example.com/bucket/folder/node-1 AWS_ACCESS_KEY_ID=... AWS_SECRET_ACCESS_KEY=...
# or Google Drive, with rclone and the same client in its settings (rclone config); a OneDrive of a person has "Apps/name of your app/" before Bloxent
export RESTIC_REPOSITORY="rclone:myremote:Bloxent/node-1"
# or, simpler for both: download the folder node-1 in the browser and unpack it
export RESTIC_REPOSITORY=/home/somebody/node-1
# or on the machine an SFTP storage lies on
export RESTIC_REPOSITORY=/home/somebody/folder/node-1

restic snapshots
```

From elsewhere restic can sign in there by itself, see [its manual](https://restic.readthedocs.io/en/stable/030_preparing_a_new_repo.html#sftp).

The list shows every backup with its short id. "Host" is the long id (UUID) of the server, "Tags" hold its name and the note. To get one back into the
folder `back`:

```sh
restic restore 1a2b3c4d --target back
```

Databases are in it under `.backups-plus/databases`, packed and encrypted. openssl asks for the key of the database files:

```sh
openssl enc -d -aes-256-cbc -pbkdf2 -in s1_shop.sql.gz.enc | gunzip > s1_shop.sql
```

### A new panel

Add the storage again with the same address and type the old keys under "Key of the storage that is already there" and "Key of the database
files from then". Then "Find old backups" in the menu of
the storage lists every server with backups there and lets you give them to a server of today.

## Games that run

A running world must not be written while it is read. For Minecraft eggs (those with the panel's `eula` feature) the console gets `save-off` and
`save-all flush`, the backup waits for "Saved the game", and sends `save-on` afterwards: also when the backup fails, is stopped, or takes longer than
the 20 minutes you can change. If the game does not confirm, the backup is made all the same and says so. For other eggs enter the commands under
"Commands for games".

## Settings

Admin, Extensions, Backups.

| Setting | At first | What it does |
|---|---|---|
| Backups per server | 30 | 0: no limit. Can be changed for a single server on the page |
| Space per server | 0 (none) | In MB, counted after leaving out what did not change |
| Shortest gap between planned backups | 1 hour | Backups by hand are not held back |
| At the same time per node | 1 | The others wait, so that games stay smooth |
| Plan for servers without one | none | Daily or weekly at night, spread over the servers |
| Keep safety backups | 14 days | Those made before something was brought back |
| Keep backups of deleted servers | 30 days | Locked ones stay until you delete them. 0: all stay |
| Check each storage every | 7 days | 0: never |
| How much of the data is read | 5 % | More finds more, but costs time and traffic |
| Warn after days without a good backup | 3 | Only servers with a plan |
| Mail the owner of a server | on | After two failures in a row, once |
| Also mail this address | none | All servers, and storages that fail a check |
| Let a game write again after | 20 minutes | Even when the backup is not finished |
| Largest database | 200 MB | Larger ones are left out, and the backup says so. 0: no databases |

## Rights

The owner of a server and administrators may do everything. For subusers there are six rights:

| Right | Allows | Needs as well |
|---|---|---|
| `ext.backups-plus.view` | see the backups | read files, to look inside or compare |
| `ext.backups-plus.make` | make, lock and note backups | |
| `ext.backups-plus.restore` | bring back files | read, create and update files; stop and start for a running server; delete files for "exactly as it was"; databases, to bring those back |
| `ext.backups-plus.delete` | unlock and delete | |
| `ext.backups-plus.download` | download, or bring back on another server | read files and their contents |
| `ext.backups-plus.plan` | change plan, rules and what is left out | |

What people do is written into the activity log of the server.

## What happens when

- **The server is deleted**: its backups stay for 30 days, locked ones until you delete them. You can give them to another server.
- **It moves to another node**: backups on S3, SFTP, Google Drive and OneDrive go with it. Those in a folder of the old node stay there and cannot be opened from the new one.
- **It is reinstalled**: the backups stay. While something is being brought back, a reinstall is refused.
- **The panel is installed anew**, or this extension was removed: add the storage again with "old key". Servers that still exist have their backups back in
  their list within some minutes; those of other servers are under "Find old backups" and can be given to a server of today.
- **It is suspended**: planned backups pause.
- **The storage is gone or full**: the backup fails with the reason on the page, is tried twice more when that can help, and the game goes on saving. A
  storage that held backups and is suddenly empty, because its disk is not mounted for example, is refused and not started anew.
- **The panel is restarted**: work goes on where it was.

## With the extension Plans

Plans can close Backups Plus for a server or for a game, and can make the shortest gap between planned backups longer. Backups that
exist stay in both cases. A closed server gets no new ones, also not by its plan, and its page cannot be opened; an administrator can
still make one by hand on the admin page. How many backups a server keeps and how much space it gets is set here and not in Plans,
because a smaller number there would throw backups away.

## With the extension Zrzur Bot

People can get these in Zrzur instead of by mail or as well: backups of their server fail or are incomplete, there was no good one for days,
a backup was brought back or could not be, and, only for those who want it, every backup that is done. The administrator can send the same to
a channel, and also problems of a storage and of the second copies, which people never get. Folders, addresses and keys are never in it.
Without Zrzur Bot the mails are sent as described above.

## What you should know

- What a server leaves out of backups (`.pteroignore` until a plan says otherwise) cannot be brought back. "Exactly as it was" would delete such
  files; it stops and names them first.
- Databases are written into the folder `.backups-plus` of the server for the time of the backup and taken away again. They are encrypted, so whoever
  sees files there (SFTP, a download, the panel's own backups) cannot read them. One database may take 30 minutes. Tables added after the backup
  stay when it is brought back. A database is only written over when the safety backup holds it.
- A backup with a file that could not be read or a database that did not work is "incomplete" and counts as a failure. What you leave out on purpose
  does not.
- Backups that are found again at a storage are locked until somebody with the right to delete unlocks them. A lock is also kept at the storage.
- A download is packed into the same folder first, so it needs free disk space on the server, and is deleted after a day.
- Switching the extension off ends what runs and tidies up. It is refused while files are being brought back over those of now, for these moments only.
- A folder on the node is lost with the node. Use a second storage for what matters.

## What leaves your panel

Nothing goes to us or anybody else. The nodes send the encrypted backups to the storages you enter, and nowhere else. Mails go through the panel's own
mail settings.

## Remove it

    blx remove backups-plus

The storages and what lies there stay, but the panel forgets all keys: **write them down first** (`php artisan backups-plus:key`). Servers and the panel's
own backups are not touched.

## Build it yourself

    blx dev

## Made by Zrzur

This is part of [Bloxent](https://github.com/bloxent), a volunteer project by [Zrzur](https://zrzur.com), the open-source group chat for friends and communities.
Questions and wishes: the issues here, or the [Zrzur server](https://zrzur.cc/zrzur).

## Licence

[PolyForm Perimeter 1.0.0](LICENSE). Copyright (c) 2026 [Zrzur](https://zrzur.com). In plain words (the licence itself is what counts):

- You may use it for free, also on a panel you earn money with.
- You may read the code, change it for yourself, and send changes back.
- You may not sell it, sell a changed version, or offer something in its place, not even for free.
- The notice with our name stays in every copy.
- Parts that came from others keep their own licence. They are named in the file.

The source is open to read; it is not "open source" in the sense of the Open Source Initiative, because of the third point.

The line "Bloxent by Zrzur" has to stay visible. Where it is removed or hidden, the extensions of Bloxent stop until it is back. The panel, its servers and its files are not touched, and nothing is sent to us. Other changes to the code are allowed as the license says.
