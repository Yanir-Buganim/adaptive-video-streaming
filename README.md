# Adaptive streaming on your Mac

Unzip the entire folder. For the results that will go into the presentation, open **Run-Experiment.command**. Chrome starts playing the real DASH video and showing the live measurements. All twenty trials run automatically in sequence (ten per algorithm). Allow about 31–35 minutes plus first-time setup. For a short demonstration, open **Live-Demo.command**. It plays one 90-second trial per algorithm and takes about three minutes. Each demo starts fresh, including on subsequent launches.

Both launchers run end to end automatically. At completion, Finder selects **Results-to-share.zip**. Upload the archive from the full experiment for the presentation. It contains the actual run logs, tables, figures, and series metadata. For the full visible experiment the archive is saved in results-visible/. Each short demo writes its own demo-…/ folder.

The Mac needs Google Chrome and Python 3.9+. The launcher sets up dependencies locally on first use. Keep the lid open and run one series at a time. An interrupted full experiment resumes from its last completed trial when relaunched. A fresh output folder is needed for a new full series. The original headless experiment can still be started with Run-on-Mac.command.

If opening a launcher from Finder is unavailable, use Terminal in the extracted folder. Run `bash Run-Experiment.command` or `bash Live-Demo.command`.

## Live dashboard

The display polls lightweight metadata twice per second on loopback, using the same video element and stream as the measured player. Bandwidth cap is the server's configured send limit. Requested bitrate is the last representation requested. Playing now is the representation of the two-second segment at the current playback position. Buffer is sampled by the player's existing logger. The shaded graph regions are the three eight-second drops. Elapsed time is the server clock from the first video request. UI work and window rendering can influence timings, so use a consistent display mode within a series. Each run records its mode.

## Clip for the presentation

Open big-buck-bunny-90s.mp4 in QuickTime or insert it into PowerPoint. This is a 90-second excerpt starting 60 seconds into the source movie. The MP4 contains the soundtrack. The DASH experiment uses the same 90 seconds of pictures, video only, to isolate video adaptation. Each run plays 45 segments of 2 seconds. Available target rates are 0.35, 0.75, 1.5 and 3 Mbps. All four encodes are H.264 at 854 × 480 and 24 fps.

Credit for the slide with the clip:
(c) copyright 2008, Blender Foundation / www.bigbuckbunny.org. Big Buck Bunny, licensed under CC BY 3.0. Excerpt trimmed and re-encoded.
Film and license: https://peach.blender.org/about/ and https://creativecommons.org/licenses/by/3.0/
Source: https://download.blender.org/peach/bigbuckbunny_movies/big_buck_bunny_480p_h264.mov.zip
dash.js 5.0.3, Dash Industry Forum. License and notices in vendor/.

## Experimental design

Ten pairs run sequentially on one Mac. Odd pairs run ThroughputRule first; even pairs run BolaRule first. Within each pair both runs have the same media and programmed schedule. Only one ABR rule is active at a time; helper rules and fast switching are disabled. Both runs use the same 12-second buffer target. Video segment HTTP response bodies are paced at the server using a shared sender and 4 KiB chunks. The nominal cap is 6 Mbps except for 20–28, 40–48 and 60–68 seconds, when it is 0.65 Mbps. Time zero is the first video segment request. Actual throughput depends on scheduling and HTTP overhead. The test does not use Wi-Fi for video, introduce packet loss, or emulate a router.

## Files inside Results-to-share.zip

- bitrate-timeline.png — median last-requested bitrate and interquartile band on a common 0.2-second grid, up to the earliest last request across trials. The full series contains ten runs per rule.
- playback-metrics.png — paired observations and means for four playback metrics.
- runs.csv and summary.csv — mean nominal bitrate over played video, quality switches per minute of video, rebuffering time after startup and startup time from player initialization. All segments have equal length; complete-playback checks verify each of the 45 segments is downloaded once, with no replacements. Run-level summary provides mean, median and sample standard deviation. Startup and stall times use the browser clock.
- pulses.csv — reference bitrate, number of requests, and latency until the first request below the pre-drop bitrate within the drop, plus an extended window through recovery until the next drop or end. An empty latency means no observed downshift in the window. Count those trials separately. Three pulses from a single playback are repeated observations from the same run.
- pulse-summary.csv — downshift and no-downshift counts for each pulse, plus median latency among responding runs.
- pair-01 through pair-10 — per-rule player events, buffer samples, player settings, server request logs, OS/browser version, and an individual pair plot. The embedded media is the entire input, so no encoding or media download is needed on the Mac.

An open idle Zoom window is fine. For cleaner timing avoid an active video call, screen sharing, or other heavy CPU/GPU work during the series. Schedule all pairs under comparable conditions.
