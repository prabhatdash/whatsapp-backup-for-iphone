CHAT BACKUP FOR IPHONE - MAC
============================

Saves the WhatsApp chats, photos, videos and voice notes of an iPhone to a
folder or external drive, and puts them back on an iPhone when you need them.
No account or login. Nothing is sent over the internet.

You need: macOS 12 or later (Apple silicon or Intel), a USB cable, and free
space for a temporary copy of the whole iPhone.


INSTALL
1. Open the .dmg file and drag the app to the Applications folder.
2. Open the app. The first time, macOS says it cannot check the app, because
   it is not registered with Apple. Close that message, then open
   System Settings > Privacy & Security, scroll down and click Open Anyway.
   This is needed only once.
Nothing else has to be installed. macOS already has the iPhone driver.


BACK UP
1. Connect the iPhone with a cable, unlock it, tap Trust and enter the passcode.
2. Click Choose and pick a folder or external drive.
3. Click Back up now and choose a password.
   WRITE THE PASSWORD DOWN. Nobody can open the backup without it.
   If the iPhone already has a backup password (from Finder or iTunes), enter
   that one.
4. Enter the passcode on the iPhone if it asks. Leave it connected.

iPhones cannot copy one app on its own. The app copies the whole iPhone first,
takes out only the WhatsApp data, and deletes the temporary copy. The first
backup can take several hours. If it stops, start it again: files that were
already copied are used again.


RESTORE
The WhatsApp chats on the iPhone are REPLACED by the ones in the backup.
Messages newer than the backup are not in it.
1. On the iPhone, install WhatsApp from the App Store.
2. On the iPhone, turn off Stolen Device Protection:
   Settings > Face ID & Passcode > Stolen Device Protection.
   Why: away from familiar places such as home or work, it can make you wait
   an hour before Find My can be turned off.
3. On the iPhone, turn off Find My iPhone:
   Settings > your name > Find My > Find My iPhone.
   Why: iOS refuses every restore while it is on, so that a thief cannot
   overwrite a stolen iPhone.
4. Connect the iPhone, find the backup in the list and click Restore.
5. Say whether the iPhone is new or already has WhatsApp chats. Chats that are
   on it now are saved first, so you can go back to them.
6. Do not unplug the iPhone. It restarts at the end.
7. Open WhatsApp and log in with the same phone number.
8. IMPORTANT: turn Find My iPhone and Stolen Device Protection on again. They
   protect the iPhone if it is lost or stolen.
The iPhone needs the same iOS version as the backup, or a newer one.


BEFORE YOU ERASE AN IPHONE
Click Check next to the backup, and wait until it says the backup is intact.
Keep a second way back as well, such as WhatsApp's own iCloud backup
(WhatsApp > Settings > Chats > Chat Backup).


IF SOMETHING GOES WRONG
- iPhone not found: unlock it, use another cable or port, connect it again.
- The location cannot be written to: drives in Windows format (NTFS) are
  read-only on a Mac without the drive maker's NTFS driver. Use a drive in
  exFAT or APFS format.
- Forgotten backup password: old backups cannot be opened. To set a new one,
  on the iPhone use Settings > General > Transfer or Reset iPhone > Reset >
  Reset All Settings. This does not delete your data.
- The chats do not appear after a restore: do not delete WhatsApp. Connect the
  iPhone and click Restore again.
- Details are saved in ~/Library/Application Support/ChatBackup/log.txt


REMOVE
Drag the app to the Trash. Your backups stay where you saved them, in the
folder WhatsAppBackups.


Use this app only for your own iPhone, or with the owner's permission.
This app is not made by, or connected with, WhatsApp or Apple.

Developed by Prabhat Das
https://github.com/prabhatdash
