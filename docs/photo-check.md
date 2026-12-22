# Photo check

Photos can carry the place, time, camera and editing history they were made with. **Photo check** on Privacy services and in Jump
to (Ctrl+K) shows those details and saves a copy without them. It does the part of ExifTool that matters before sharing a photo,
so no extra program is needed.

1. Click **Choose photos** and pick one or more JPEG or PNG files. Location, dates, camera, owner, serial numbers and software are listed.
   Editing history, captions and data hidden after the picture are reported as present.
2. Click **Save clean copies**. Each photo with hidden details gets a copy next to it named `name (clean).jpg`. Share that one.

- Everything runs on this PC. No vault, network, upload or added package is used, and nothing is recorded.
- The original is never changed and no file is overwritten. The copy is read again after saving and deleted if any detail remains.
- The picture data is copied unchanged, with its colour profile and rotation. Everything else is dropped, including the extra
  pictures or video some phones append.
- iPhone HEIC, WebP, video and PDF files are not supported. Export them as JPEG or PNG first.
- It cannot hide what the picture shows, such as faces, street signs, screens or number plates.
- Copies you already shared keep their details. Many social sites remove them, but do not rely on it.

Tests use generated pictures only.
