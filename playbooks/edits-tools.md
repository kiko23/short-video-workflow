# Edits MCP tool list (editor screen)

Dumped from `appState` with a project open, schema 2026.10.19-1, Dec 1, 2026. 288 tools. Regenerate after an Edits update.


### ai (3)
- `trackObject`: Track an object described in words through a clip with SAM 3; returns its normalized box (origin top-left) per sampled frame
- `describeClip`: List what's in a clip, library item or photo with on-device MetaAISceneX: caption categories, captions, topics and vibes with scores, plus an aesthetic score. Use the labels as trackObject prompts
- `transcribeClip`: Transcribe a clip's audio with the captions model, in parallel 3-minute pieces for long recordings; returns each word with start and end (timeline seconds for a clip, source seconds for a library item), without adding captions. A library item goes on the main track first when the timeline holds no other footage, so the person sees it while it transcribes, and is taken off again if transcription fails; clipId is the item's clip on the timeline, for transcriptJumpCut; it also returns lines (phrases with their word ranges, for choosing transcriptJumpCut lines; not for showing the person) and the transcriptId transcriptJumpCut needs

### analysis (11)
- `audioLevels`: RMS level envelope in dBFS for a clip, library item or file, with its noise floor and speech level
- `quietPoint`: The quietest 10 ms near a time, for landing a cut between words
- `findPauses`: Stretches of near-silence in a clip, library item or file
- `loudness`: Integrated loudness (LUFS, ITU-R BS.1770) and sample peak of a clip's span, a library item or a file. samplePeakDb reads the mono mixdown (a stereo file with matching channels reads about 3 dB high); channelPeaksDb and maxChannelPeakDb read each channel of a mono or stereo source
- `probeMedia`: What a file holds: duration, whether it has audio and video, channels, sample rate, size and frame rate
- `audioSpectrum`: Steady tones that stand out of a clip's average spectrum (hum, whine), with frequency, level and prominence
- `audioOnsets`: Note and hit onsets in a clip's audio, and the tempo that best fits them
- `audioChords`: Chords over time from 12-bin chroma matched to major, minor, sus and seventh shapes
- `sampleFrames`: Source frames of a clip, library item or file at given times, as PNGs (the unedited media; use frameSheet with no id, or captureFrame, for the edit)
- `frameSheet`: A labelled contact sheet in one image (returned inline, and saved as a PNG): the rendered edit at timeline times, a clip, library item, photo or file, or many library items at once (one cell each, labelled with its name; items lists them in order)
- `detectCuts`: Camera cuts in a clip, library item or file, and its shots grouped by angle (e.g. wide and two close-ups)

### audio (3)
- `getSound`: Read a clip's volume in dB and its Voice Enhance settings (reduce noise, enhance voice, 0-100)
- `setSound`: Set a clip's volume in dB (boosts above 0 dB) and its Voice Enhance settings, as the Sound panel does
- `processAudio`: Render a clip's or library item's audio through EQ, notches, voice isolation, gain and loudness normalisation, keeping the picture untouched

### automation (1)
- `jobStatus`: Poll a job that outlived its request: waits briefly for it, then returns the final result, or running with progress

### captions (9)
- `generateCaptions`: Generate captions from the composition audio in one undo step, replacing that source's captions, or every caption except lyrics when the run covers every audible source
- `captions`: Get all caption elements with id, text, startTime, endTime, isTranslated, translatedLanguageCode
- `deleteCaptions`: Delete captions (single by id or all)
- `setCaptionStyle`: Set caption style preset
- `setCaptionHighlightColor`: Set the highlight color on every caption
- `editCaption`: Edit the text of a caption element
- `splitCaption`: Split a caption element at the given time
- `mergeCaptions`: Merge a caption with an adjacent caption
- `setCaptionHighlights`: Highlight exactly these words of a caption, as clicking words in the transcript does

### color (4)
- `getColor`: Read a clip's colour tools in model units: grade sliders, colour wheels, HSL per band, and tone-curve knots
- `setHSL`: Set hue, saturation or luminance for one colour band of a clip's HSL tool; other bands and fields are kept
- `setColorWheel`: Set the hue or intensity of one of a clip's colour wheels (shadows, midtones, highlights, global)
- `setCurve`: Replace one channel of a clip's tone curve with the given knots; other channels are kept

### editing (67)
- `select`: Select the clip at the current playhead position
- `split`: Split the selected clips, or the main-track clip if none is selected, at the playhead
- `splitClip`: Split a clip by id at its midpoint: seeks there, selects it, then splits at the playhead
- `splitAt`: Split one element at many times in one undo step; playhead untouched, a selected element's pieces stay selected
- `duplicate`: Duplicate a timeline element by id as one undo step
- `setLayerVisibility`: Set a timeline layer visible or hidden by index
- `extractAudio`: Extract a video clip's audio onto a music track (timeline core)
- `addBeatMarker`: Add a hand-placed beat marker to an audio element (timeline core)
- `removeBeatMarker`: Remove a beat marker by index from an audio element (timeline core)
- `setBeatDensity`: Set the beat-marker density filter on an audio element (timeline core)
- `beatMarkers`: List an audio element's visible beat markers with timeline and source times
- `delete`: Delete the currently selected elements
- `undo`: Undo the last operation
- `redo`: Redo the last undone operation
- `addText`: Add a text overlay at the playhead
- `setTextPosition`: Move a text element to normalized canvas coordinates
- `setTextStyle`: Set a text element's size, bold, italic, color, alignment, letter spacing, or box width
- `setEmphasis`: Set a text element's emphasis style, e.g. `backgroundPill` for a background behind the text
- `applyTextPreset`: Apply a named text style preset (font, colour, effect, animation) from the app's text styles, e.g. to all titles at once
- `setTextAnimation`: Set a text element's entrance animation
- `setTextFont`: Set a text element's font family
- `editText`: Set a text element's content
- `clearSelection`: Clear the current selection
- `copy`: Copy selected elements to clipboard
- `cut`: Cut selected elements to clipboard
- `paste`: Paste clipboard elements at the playhead
- `selectAll`: Select all elements across all tracks
- `trim`: Trim an element's in or out point
- `trimStart`: Trim selected clip from start to playhead (remove content before playhead)
- `trimEnd`: Trim selected clip from playhead to end (remove content after playhead)
- `move`: Move an element to a new start time
- `reorderClip`: Move a main-lane clip to a position index
- `selectById`: Select an element by its UUID
- `selectTimeRange`: Select every main-track clip, or with allTracks every element, inside a timeline span in one step
- `addTransition`: Add a transition at a video-track boundary
- `removeCatalogItem`: Remove one applied catalog item (filter, LUT, effect) by instance id, without undoing other work
- `updateCatalogItem`: Change one applied catalog item's intensity by instance id
- `setRippleTiers`: Set both ripple tier toggles
- `setMediaPanelSort`: Set the Media Panel sort (opening the panel if closed) through the real UI path: stored app-wide for every panel, and in the project's Project.db
- `setMediaPanelFilter`: Set the Media Panel type filter (opening the panel if closed): stored app-wide for every panel, and in the project's Project.db
- `addAdjustmentLayer`: Insert an adjustment layer, at the Insert-menu default geometry or an explicit one
- `addShape`: Add a filled rectangle (optionally rounded and translucent) as an overlay on a new top layer, e.g. a box behind a title or a scrim
- `setTransformKeyframes`: Replace a clip's keyframes with position, scale and rotation keyframes at clip-relative times
- `setTransformKeyframe`: Add or update one transform keyframe at a timeline time
- `removeTransformKeyframe`: Remove the transform keyframe at a timeline time
- `getTransformKeyframes`: List an element's transform keyframes in time order
- `setCanvas`: Set the project canvas aspect and/or frame rate in one undo step; transforms keep their normalized positions
- `dismissToast`: Dismiss the currently visible tool-toast, if any
- `convertToOverlay`: Convert a main-track clip to an overlay lane
- `convertToMain`: Convert an overlay clip back to a main lane
- `moveToLayer`: Move an element to another layer at the same start time
- `setTransform`: Pose an element's position, scale, and rotation
- `setTransforms`: Pose many elements in one undo step; per-item results, ok false if any item failed
- `splitScreen`: Build a two-panel layout from one element in one undo step: panel 1 is a muted copy on a new track above, a blur/colour background a muted filled copy below
- `autoReframe`: Fill the canvas with each video element while keeping its subject in frame, in one undo step; wide shots can become stack2 split screens, and POV footage with no subject can keep the trail ahead in view
- `getTransform`: Read the position, scale, rotation, and mirror flags an element shows at the playhead
- `setFlip`: Mirror an element horizontally and/or vertically
- `applyFilter`: Apply a catalog filter to a video clip
- `addOverlay`: Import media as a picture-in-picture overlay
- `addSticker`: Add a bitmap sticker overlay at the playhead
- `addStickerFromCutout`: Cut the subject out of an element into a masked overlay
- `setColorGrade`: Grade a video clip or adjustment layer's color (exposure, contrast, saturation, ...)
- `applyEffect`: Apply a catalog video effect to a clip
- `applyLUT`: Apply a built-in Adjust LUT to the clip or Adjust layer with this id, or as an Adjust > Presets tile tap does: to the selected clips, else a selected Adjust layer, else a new adjustment layer. The result names each element that got it, with its time range
- `importLUT`: Import a .cube LUT file into the LUT library, as Adjust > Presets > LUTs > Import LUT does for one file: it is listed in the LUTs tab, then applied to the clip or Adjust layer with this id, or to the selected clips, else a selected Adjust layer, else a new adjustment layer. The result gives the library id and each element that got it
- `applySubjectEffect`: Import a CutoutMaskStore as a clip's subject mask and apply a subject effect
- `slipClip`: Slip a clip's content window without moving timeline bounds

### export (4)
- `export`: Export the current project to a video file
- `exportStatus`: Get current export progress and state
- `cancelExport`: Cancel an in-progress export
- `setExportSettings`: Set encoder settings for the next export; the first call that sets the quality row (resolutionType, aspectRatio, quality, dynamicRange, frameRate) sets all five, and later calls may change any of them

### input (9)
- `tap`: Tap at the given coordinates
- `double-click`: Double-click at the given coordinates
- `right-click`: Right-click (context menu) at the given coordinates
- `drag`: Drag from one point to another with optional modifier keys
- `synthDrag`: Synthesize an in-process mouse drag via the app event queue (fallback when BaselBuilder mouse is unavailable)
- `synthTap`: Synthesize an in-process mouse click via the app event queue (fallback when BaselBuilder mouse is unavailable)
- `keystroke`: Send a keystroke or type characters. Pass either 'characters' (to type text) or 'key' (to press a named key like 'return', 'tab', 'escape', 'delete', 'space', 'left', 'right', 'up', 'down', or a single letter), not both.
- `scroll`: Scroll at the given coordinates
- `magnify`: Simulate a pinch-to-zoom (magnification) gesture

### inspection (40)
- `stream/config`: Configure stream FPS and JPEG quality
- `stream/stop`: Stop the active MJPEG stream
- `listTextPresets`: List text style preset names applyTextPreset accepts, by category
- `listTextAnimations`: List text animation ids setTextAnimation accepts
- `listTransitionsCatalog`: List Mac-authorable transition filter ids addTransition accepts, including normal to remove
- `transitions`: List all transitions on the composition, per track
- `state`: Get current editor state (time, duration, playing, clip count, boundaries)
- `clips`: Get video clips (id, trackId, startTime, endTime, duration, source in/out), filtered and paged
- `tracks`: Get all tracks with type, behavior, and element count
- `elements`: Get elements across all tracks with full metadata, filtered and paged
- `getElement`: One element by id, with applied catalog items and (for text) content, color, alignment, animation, letter spacing and box size
- `getAdjustState`: Get Adjust filter state for selected element — verifies sliders at default (0)
- `rippleState`: Get the ripple tier toggles plus the magnet and snap flags
- `getMediaPanelSort`: Get Media Panel sort/filter UI state, the app-wide stored setting, and the per-project Project.db values
- `getMediaPanelItems`: List the Media Panel grid's items in display order
- `mediaStatus`: Get media status for all elements
- `mediaBin`: List media-panel assets with name, duration, codec, and dynamicRange
- `captureSourceFrames`: Raw source frames of a library item or timeline element at given times, ignoring transform, crop and effects, as images in request order
- `detectShots`: Shot changes in a video library item or timeline element: exact source-frame cut times, project-grid timeline times, shots and dissolves
- `detectSubjects`: Faces and people in a library item or timeline element, sampled over a time range, with boxes and per-shot track ids
- `listSpeedCurvePresets`: List speed curve preset ids setSpeedCurve accepts
- `operationEntries`: List a clip's operation entries, oldest first, with status and progress
- `getCanvas`: Get the project canvas width, height, aspect (e.g. 9:16) and frame rate
- `captureFrame`: Render the exact composition frame at the playhead as a base64 JPEG (export-pipeline, like previewVideo)
- `previewVideo`: Start rendering a composition range (or a media-bin asset range with aliasId) to sampled frames + optional MP4; returns the resultId it will publish (poll previewVideoStatus, then fetch previewVideoFrames by id)
- `previewVideoStatus`: Poll previewVideo render state (lightweight by default; includeFrames=true for the full result)
- `previewVideoFrames`: Fetch a finished previewVideo render's frames by resultId
- `speedPanel`: Read the presented Speed panel's tab, Curves tab visibility and reversed-clip state
- `valueFields`: List the text each visible tool value field (MCEDraggableValue) shows
- `exactElementValues`: Report each element's stored opacity, volume and alpha keyframe values as exact text and bits
- `getToast`: Read the currently visible tool-toast, if any
- `listCaptionStyles`: List caption style preset names setCaptionStyle accepts, by category, and the styles saved to their account ("saved"), which generateCaptions and setCaptionStyle take by name too
- `licensedMusicStatus`: Per licensed-music clip: the alias's resolved asset (licensed flag, audioAssetID, availability, window completeness) and the library's managed rows for the song
- `sampleOutputLevel`: Sample the playback output metering tap for N seconds and report peak levels; start playback first
- `listFilters`: List catalog filters applyFilter accepts, including normal to clear
- `listEffects`: List catalog video effects applyEffect accepts, including none to clear
- `listCatalogKinds`: List every catalog kind listCatalog serves, with the tool and param that applies each kind
- `listCatalog`: List items of one catalog kind, with query / category filtering and cursor paging
- `getCatalogItem`: Describe one catalog item: its apply tool/param plus the params the apply tool accepts for it
- `getCapabilities`: Global rules for driving the editor: schema version, time/canvas/rotation/color conventions, catalogs and recipes

### media (48)
- `addMedia`: Import a media file from disk and add it to the timeline. A video or photo goes on the main track at the cut nearest the playhead, and the playhead moves to its end. Audio leaves the playhead alone: with no music or imported audio yet, it starts at 0 and runs to the timeline's end (on an empty timeline, the whole song); otherwise it starts where the first audio track ends and runs to the timeline's end, at least 3 s; either way never past the song's end. The answer gives the clip's start and end. To place it elsewhere, importToMediaBin it, then addMediaPanelItemsToTimeline with atEnd for the end of the timeline, or startTime for a set time (on a new overlay or audio track)
- `addGif`: Import a GIF file as a true gif element
- `addLibraryMedia`: Add media library items to the timeline at the playhead, as the media panel's Add does (addMediaPanelItemsToTimeline's atEnd puts one at the end)
- `clipMetadata`: Capture metadata from a clip's source file: date and time shot, GPS location, camera and lens, resolution, frame rate, codec, HDR, audio format
- `importToMediaPanel`: Import a media file into the Media Panel only (opening the panel if closed), as its Import button does. Only sandbox-reachable paths work: bundled assets, user-selected files, or ~/Movies; failures name the exact cause and show no dialog
- `relinkMedia`: Relink offline media to the file at an absolute path, as Relink Media does once its file picker returns that file: every clip playing it follows, and it can't be undone. Refusals (online media, media the app keeps for a clip, AI-generated media, a different media kind, the Trash, a missing or unreadable file) leave the media as it was and say why
- `addMediaPanelItemsToTimeline`: Add Media Panel items to the timeline, as the cell + (one) or Add N (several) does; startTime/sourceIn/sourceOut/trackId/atEnd place one alias explicitly (atEnd: at the end of the timeline rather than the playhead). A main-track clip of another shape than the frame is zoomed to fill it, centred, as its own undo step (filledScale, croppedPerSide; fillError if it couldn't be); one too wide to zoom without asking (landscape in a vertical frame) stays whole and comes back with fillsCanvas false and the fillScale it needs
- `replaceElementMedia`: Replace a clip's media, as a media-panel drop onto the clip does
- `replaceAudio`: Replace a music clip's audio, as the audio tool's replace flow does
- `importToMediaBin`: Import a media file into the media panel without placing it on the timeline
- `searchMedia`: Search the project's imported timeline media by name
- `openSoundEffectsLibrary`: Open sound effects library — now launches real SFX tool (was stub)
- `addSoundEffect`: Add a sound effect onto the timeline — bundled name or catalog id/title from searchSoundEffects
- `previewSoundEffect`: Preview sound effect — plays the real preview for a catalog id/title (was stub)
- `dragSoundEffectTrack`: Move a sound effect by delta seconds and, with newTrack, onto a track of its own
- `muteSoundEffect`: Mute sound effect — now zeroes real volume (was stub)
- `deleteSoundEffect`: Delete sound effect — now removes the real element (was stub)
- `replaceSoundEffect`: Replace sound effect — now swaps real media (was stub)
- `splitSoundEffect`: Split sound effect — now splits the real element (was stub)
- `searchSoundEffects`: Search the server sound-effects catalog or browse one category
- `listSoundEffects`: List bundled sound-effect names; searchSoundEffects discovers the server catalog
- `openMusicLibrary`: Open the music library (the toolbar's Audio tool), or keep it open; returns its tabs, or fails if it doesn't open
- `browseMusicCategories`: Browse music categories — now fetches real feeds (was stub)
- `getMusicTrackList`: Get music track list for a tab from the track catalog
- `addMusicTrack`: Add a library music track by title or audioAssetId through the real song import; reports success only when the music element is in the composition
- `removeMusicTrack`: Remove music track — now actually deletes selected element (was stub)
- `searchMusic`: Search music — now queries the real library search (was stub)
- `getMusicTrackDetails`: Get music track details from the track catalog by id or exact title
- `expandMusicClip`: Expand music clip — now moves element via moveElement (was stub)
- `favoriteMusicTrack`: Favorite music track — now bookmarks via the real API (was stub)
- `getSavedTracks`: Get saved tracks — now fetches the real Saved tab (was stub)
- `getSyncState`: Get sync state — reads real playback and mix state (was hardcoded)
- `trimMusicClip`: Trim music clip — now trims via real adapter (was stub)
- `previewMusicTrack`: Preview a catalog track by id or exact title through the product preview player
- `listMusicTracks`: List music library tracks with full metadata. A query searches across tabs (it overrides tab); license filters to any/royaltyFree/licensed. Each track carries license {type, importPath}: royaltyFree wins the type when both server flags are true, and importPath follows the licensed flag.
- `addSongToComposition`: Add a library song to the composition: obfuscated window for licensed and royalty-free tracks, full file for the rest
- `getAudioState`: Get audio state — real speed/volume read (stub fallbacks dropped)
- `muteTrack`: Mute track — real volume-0 write (stub echo dropped)
- `unmuteTrack`: Unmute track — restores recorded gain (stub echo dropped)
- `getVolume`: Get volume for an element as a linear gain fraction in 0...10 (0 = silent, 1 = unity/0 dB neutral, 10 = +20 dB max boost); same scale as /elements, `getAudioState`, and `exactElementValues`
- `openVolumePanel`: Open volume panel — real tool launch, UI-unit readback (scales fixed)
- `dismissVolumePanel`: Dismiss volume panel — real toolPresenter.dismiss, presentedTools readback
- `cropClip`: Crop clip — applies a real crop rect through setElementCrop
- `applyAdjust`: Apply adjust — writes a real slider value (was stub)
- `showAdjust`: Show Adjust — scrolls right side panel to bring Adjust tool into view and opens panel with sliders at default
- `trimClip`: Trim clip — trims via adapter trimElement
- `openMediaManager`: Open the Media Panel in the sidebar, as the toolbar's Media button does; fails if it doesn't open
- `importMedia`: Import media onto the timeline — uses real addMediaFromPath. Only sandbox-reachable paths work: bundled assets, user-selected files, or ~/Movies; failures name the exact cause

### navigation (13)
- `appState`: Get current app screen (home/editor/loading)
- `projects`: List available projects with names and dates
- `newProject`: Create and open a new project
- `openProject`: Open an existing project by ID or name
- `closeProject`: Close the current project and return to home
- `saveProject`: Save the current project composition to the library database
- `deleteProject`: Delete a project by ID
- `renameProject`: Rename a project by ID
- `toggleFavorite`: Set a project's favorite status with value, or flip it when value is omitted; the open project when no id is given. Returns isFavorite and changed
- `togglePin`: Set a project's pinned status with value, or flip it when value is omitted; the open project when no id is given. Returns isPinned and changed
- `homeSelection`: Get home-grid bulk selection (mode + selected project IDs)
- `title`: Get the current project title
- `setTitle`: Rename the current project

### playback (10)
- `seek`: Seek the playhead to a position. Pass 'seconds' (e.g. 2.5 = 2.5s into the timeline). Do NOT use 'time' — the parameter is called 'seconds'.
- `play`: Start playback. Returns once playback runs, or with ok false when the press was refused, dropped, or unresolved after 20 s. A press made while the player loads, as right after an edit, is held until the load lands; waitedMs says how long.
- `pause`: Pause playback
- `step`: Step forward or backward by frames
- `getLoop`: Get whether looping is enabled
- `setLoop`: Set looping on or off
- `jumpToNextClip`: Jump playhead to the next clip boundary
- `jumpToPreviousClip`: Jump playhead to the previous clip boundary
- `playFromStart`: Seek to the beginning and start playback
- `togglePlayback`: Toggle between play and pause

### settings (4)
- `setFrameRate`: Set the project frame rate
- `setAspectRatio`: Set the project aspect ratio (canvas shape)
- `setProjectDynamicRange`: Set the project dynamic range (SDR/HDR picker); confirm with projectDynamicRange
- `projectDynamicRange`: Get the open composition's dynamic range

### text (8)
- `listFonts`: List the product font catalog by tab
- `importAccountFont`: Import a font file into the account's imported-font library, which the font picker lists under Imported the next time it opens; with textId, also set it on that text element as picking it there does
- `listAccountFonts`: List the account's imported fonts with the md5 of each stored file
- `deleteAccountFont`: Delete an entry from the account's imported-font library
- `dragTextHorizontallyBlocked`: Drag text horizontally blocked — now verifies real element count via getAllElements (was stub)
- `createTextSticker`: Create text sticker — now inserts a real sticker (was stub)
- `applyTextToSpeech`: Synthesize a text element's content and attach it as voiceover
- `setTextVisibility`: Set text visibility — now backed by real opacity (was stub)

### tools (30)
- `tools`: List tool ids and the open tool panels; each presentedTools entry's surface is toolbar (the panel beside the left rail) or inspector (the right sidebar)
- `selectTool`: Open a tool by identifier. A tool on the left rail opens in the panel beside the rail, replacing the panel shown there; other tools open in the right sidebar. Action tools such as reverse run instead of opening a panel
- `dismissTool`: Close toolbar tools and non-inspector panels; inspector panels such as text or transform stay open
- `toggleMaskKeyframe`: Add or remove the mask keyframe at the playhead through the open mask tool
- `dismissSpeedPanel`: Dismiss speed panel — real toolPresenter.dismiss, presentedTools readback
- `dismissTransformPanel`: Dismiss transform panel — real toolPresenter.dismiss, presentedTools readback
- `dismissOpacityPanel`: Dismiss opacity panel — real toolPresenter.dismiss, presentedTools readback
- `scrollToTool`: Scroll the right sidebar so the given tool panel is at the top (or closest); a tool on the left rail opens in the panel beside the rail instead
- `setCrop`: Crop zooms the element into a normalized 0-1 rect; the element's on-canvas size is unchanged
- `clearCrop`: Remove the crop from an element
- `setMask`: Set a parametric shape mask on an element; rectangle masks in place (size kept, outside transparent)
- `setSpeed`: Set the playback speed of an element
- `setSpeedCurve`: Apply a speed-ramp curve preset to a video element — the canonical speed-curve path (use over the DEPRECATED panel preset actions)
- `setReversed`: Toggle reversed playback on a video element
- `reverseClip`: Start reversing a video clip without waiting for the transcode
- `cancelReverse`: Cancel an in-flight reverse transcode for a clip
- `setVolume`: Set the volume of an element as a linear gain fraction in 0...10 (0 = silent, 1 = unity/0 dB neutral, 10 = +20 dB max boost)
- `setFade`: Set the audio fade in/out durations of an element
- `setDucking`: Set auto-ducking behavior on an audio element
- `toggleKeyframe`: Toggle a media keyframe for a property at the playhead
- `setKeyframeEasing`: Set the easing preset on the media keyframe at a time
- `setOpacity`: Set the opacity of an element
- `removeSpeedPanelCurves`: Clear the curves of the presented Speed panel's selection, as its Remove speed curve button does
- `dragSpeedPanelCurve`: DEPRECATED: prefer setSpeedCurve({id, preset}). This drives the Speed panel's internal callback, which is currently refused (it crashed the app twice via reflection).
- `selectSpeedTab`: Switch the presented Speed panel's tab, as its tab bar does
- `selectSpeedPanelPreset`: DEPRECATED: prefer setSpeedCurve({id, preset}) — the direct path. This drives the Speed panel's internal callback, which is currently refused (it crashed the app twice via reflection).
- `editValueField`: Type into, or arrow-step, a tool value field through the field's own delegate callbacks
- `selectVolumeTab`: Switch the presented Volume panel's tab, as its tab bar does
- `setSoundBypass`: Flip the presented Volume panel's on/off toggle for the selection, as its header switch does
- `setVoiceEnhance`: Commit both Voice Enhance amounts for the selection through the presented Volume panel

### tts (1)
- `listTTSVoices`: List all available text-to-speech voices

### utility (1)
- `wait`: Wait for a specified duration (server-side sleep for deterministic timing in batch mode)

### voiceover (20)
- `startVoiceoverRecording`: Start recording voiceover audio
- `stopVoiceoverRecording`: Stop recording voiceover audio and save the clip
- `cancelVoiceoverRecording`: Cancel the current voiceover recording without saving
- `getVoiceoverRecordingState`: Get the current voiceover recording state, duration, and audio level
- `getVoiceoverAudioLevels`: Get the current voiceover audio level
- `listVoiceoverClips`: List all voiceover clips in the composition
- `deleteVoiceoverClip`: Delete a voiceover clip by its element UUID
- `getCountdownEnabled`: Get whether the recording countdown is enabled and its duration
- `setCountdownEnabled`: Enable or disable the recording countdown
- `openTeleprompter`: Open the teleprompter overlay
- `closeTeleprompter`: Close the teleprompter overlay
- `getTeleprompterText`: Get the current teleprompter text and settings
- `setTeleprompterText`: Set the teleprompter text content
- `listTeleprompterScriptKeys`: List persisted teleprompter scripts by composition ID
- `recordVoiceover`: Record voiceover — now imports count clips as real voiceover (was stub)
- `setVoiceoverVolume`: Set voiceover volume — now writes real element volumes (was stub)
- `toggleApplyAll`: Toggle apply all — sets the voiceover panel mode (no product backing)
- `getVoiceoverPanelState`: Get voiceover panel state — reads the panel mode (no product backing)
- `getVoiceoverState`: Get voiceover state — reads real voiceover volumes (stub fallback dropped)
- `slipVoiceover`: Slip voiceover — now moves element via real moveElement (was stub)

### zoom (2)
- `getZoom`: Get the current zoom level
- `setZoom`: Set the zoom level
