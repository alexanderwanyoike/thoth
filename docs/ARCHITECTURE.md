# Architecture

How Thoth's code is built, and the rules that hold it together. The decisions
behind it are [Thoth ADR 0001](adr/0001-a-modular-monolith-with-layers-in-each-module.md)
(modules and layers), [Thoth ADR 0002](adr/0002-dependency-injection-by-hand.md)
(dependency injection) and
[Thoth ADR 0003](adr/0003-extension-points-are-typed-registries.md) (extension
points). Thoth's words (Conversation, Engine, Program and the rest) are
defined in [CONTEXT.md](../CONTEXT.md). Names from the code, such as `Turn`,
are in code font.

This doc describes the design Thoth is moving to. The code gets there one PR
at a time, and every PR that moves code updates the table below.

## Where we are

| Part | State |
|---|---|
| `conversations` | Partly: its Engine port for the context window, the Hearing use case with its report port, and asking: Ask, Queue (queued or sent now), TakeBack and Stop are use cases, with a presenter that has no GTK; each Harness operation names its Conversation, an ask with no ID starts one and returns its ID and message, the Harness follows all opened Conversations and reports their events, LiveConversations keeps them by ID and applies each change before a Screen sees it, AnswerWork records commands, credits commits, reads changes and proposals and moves Conversations into their first Program project regardless of screens, and the window keeps only its selection and unnamed draft; the history: LoadHistory, OpenPast, Archive and Delete are use cases over small ports the Harness fits, and unread is a use case over a repository port with a file adapter; ScreenPresence tracks the visible Screens, and ConversationNotices decides when to send through a notice port; a Conversation and its answers are its data, and an answer's state is a state machine that refuses a move it does not allow; whether an answer waits for the person is said once, on the answer, and read by the Conversation, the rail and the sidebar; for the sidebar, working comes from the Harness's running sessions and done from the unread record, each the one that knows it; the logged Engine wraps any Engine and writes what crosses the port to the Thoth log, the questions sent and the events of Thoth's own sessions among it, and what only a use case knows is logged by that use case (see the programs and permissions rows); the Harness writes nothing to the log and is built without it; the Projects a person creates are its data, kept by the Projects use case over a repository port with a JSON file adapter, and the history read carries them; a Screen names picks by path or URI, so Ask and Queue send only what @ offers in the folder the Harness follows the Conversation in, found again by OfferedPicks from the Program's files that resolve, through links, inside it and the connectors' resources there, and refuse anything else with ReferenceRefused; the KeepAttachment use case reads a file's kind from its first bytes, refuses anything but an image or a video, and keeps a copy through an AttachmentStore port whose file adapter writes under Thoth's data and forgets copies never sent after a day; Ask and Queue swap each attachment a question names for the store's own copy, found by its id alone among the unsent copies and those kept with that Conversation, so a Screen cannot name another file and trying again sends the pictures again, and report an attachment the Engine refuses as a turn not sent; Ask first asks the Engine, once it has connected, whether each attachment goes only as stills, and swaps such a video for stills made through the media module's VideoStills port into a temporary folder that lasts until the Engine has the question, with a note for the model that says what they are (Queue does not yet); once the Engine has a question (opencode reads each file before its send call returns), they move its copies into `attachments/sessions/<session>/` with one record a message in `sent/<message>.json`, best effort as the question is already sent, and the unsent copies go only once all is kept and recorded; Sent carries where they are kept, so the turn on screen points at them, and a reopened Conversation reads each turn's pictures from those records through PastRecords, and Delete removes that folder while Archive keeps it; Hearing keeps the pictures a tool gave back in that folder too, under `shown/<call>-<n>`, through the ShownPictures port, and passes the event on with the kept files in place of the bytes, which the Conversation puts on the tool's step, or, for a call with no step (opencode's code tool, which runs connectors), on its turn; a picture is kept only when its bytes are an image of at most 64 MiB, written without following a link, and a failed write leaves the answer going without it |
| `programs` | Partly: Try prepares a launch for the Screen, Install and Fix are use cases, a Program card's status is a state machine, and the use cases report it through a report port; showing a question's changes and Go back are the ShowChanges and GoBack use cases, worded by a presenter with no GTK, and GoBack logs how far it went back; the Programs in ~/Code are read as Program values through the ProgramCatalog port, whose adapter is, besides the composition root, the one Thoth module that imports Osiris's Programs; review is still in the window |
| `permissions` | Partly: its Engine ports for saved rules and the requests a session waits on; what is decided about a request is its data; how a request is answered is a policy, AutoMode or AskThePerson, which the Harness asks and Policies chooses from the person's Auto mode setting, a port with a file adapter, and TurnAutoMode is a use case; an approval card and a form are answered by the AnswerApproval and AnswerForm use cases, and saved rules are read and taken back through SavedRuleJobs over the Engine's saved rules port; asking for and answering an admin password is the AdminRequests use case, which holds each request until it is answered once or expires after 290 seconds, reports the deadline and the distinct expiry reason, and hands the password to the helper's call only, a D-Bus adapter in permissions; judging a request, the process checks behind it and the helper's answer are functions in its application layer, and the request, its command's kind, the verdicts and the helper's paths and D-Bus names are its data; AnswerApproval logs the person's answer, AutoMode what it allows and AdminRequests an admin password answer, without the password |
| `tools` | Partly: reading, choosing, keeping and declining skills, and reading, saving and removing connectors, are use cases with repository ports, which also give the picker its offers, for the Engine's config, the person's skill files and the decisions in the log; Thoth's own tool servers are still in `thoth/apps`, and their picture tools log the path of each picture they make with the change |
| `accounts` | Partly: the opencode Engine's Providers are an adapter in it; the port and its data are still in its `__init__.py`, and ModelSelection owns the saved model settings and model choice; the menu and Providers page use the Way in |
| `media` | Done: its files are in its layers, the daily limit wraps any image maker (LimitedMaker, with NotSpent for a picture refused before spending), the FAL key and the limit are set through the MediaSettings use case, and the tool servers make and keep pictures through the Pictures use case, over ports for the person's choice of Image model and their Pictures folder; stills of a video come through the VideoStills port, whose ffmpeg adapter times the video by its header or, with none there, by its last frame, and leaves out a still past the last frame |
| Child permissions | The opencode adapter follows `parentID` to the Conversation for live and recovered permissions. The Harness keeps the requesting session for the reply. |
| Answer embeds on the Way in | Hello version 11 adds `embeds.fetched`, `embeds.allowed` and `embeds.allow`, for box Screens only. The WebPictures use case fetches an answer's https picture or video only from a site the person allowed, kept one a line in `~/.config/osiris/harness/picture-sites`: an answer the model was tricked into writing could carry a secret in the address. WebEmbeds downloads it, no larger than 64 MiB and only when its first bytes are a picture or a video, into `~/.cache/osiris/harness/embeds`, and the window draws the path as it draws a file. The window asks "Show pictures from <site>?" first, shows that it is loading, and why when it cannot. |
| History on the Way in | Hello version 8 adds `model` to each `history_entry` for local and remote Screens. It is the usual model form or null, read from the Engine's session list. |
| Tool calls on the Way in | Hello version 13 carries `ActionFields` on tool calls and steps. A text field can reference an identical string in the same form's input as `{"input": "key"}` so a write sends its contents once. A visible or queued approval card takes the call off the snapshot's pending list. Its held step keeps the input and fields until the decision arrives or the card closes. Finished calls leave the pending list even if the decision comes later. |
| Tool and answer deltas on the Way in | Hello version 14 sends `ToolCalled`, `Answered`, `Allowed`, `Refused` and `Delivered` with no snapshot, and `ToolFinished` with no snapshot unless the turn served more Osiris tools, whose steps only the service adds. The Screen applies each one to its copy as it does a streamed word, and fetches the Conversation again after a gap. A line from the service can be 32 MiB. |
| Accounts on the Way in | Hello version 12 adds `needs_sign_in` to each `provider`: the Engine's reason to sign in again, or null. The Providers presenter decides card order, search visibility and sign-in actions. |
| Sidebar folds | The window keeps folded folders in `~/.local/state/osiris/harness/sidebar-folds.json`. Home identifies loose Conversations. Opening a Conversation reveals its group. The history presenter shows each folded group's most urgent status, in the same order as a Conversation: Waiting for you, Working, Done. |
| Project files | The Canvas and the @ picker ask `WorkspaceReads` for files by folder. The service's `ProjectFiles` adapter runs the packaged ripgrep through Osiris's command runner. It returns relative paths, respects ignore files even outside Git, and skips Home, dependency folders and symlinks. The Canvas keeps the Program metadata for matching source folders and identifies tabs by folder and relative path. Other Projects do not enter the Program catalog. |
| Answer selection | GTK maps a drag to positions in the rendered answer. The selection presenter returns the text to copy and the ranges to highlight. |
| `log` | Not yet |
| `engine` | Partly: Engines register by name in `bootstrap/engines.py`, and the composition root rents the one it names; the adapters for opencode's service turn its HTTP errors into Engine errors (`EngineBusy`, `EngineNotFound` and `EngineError`, each with opencode's text), so only an adapter imports `HttpError`, which `tests/test_http_errors_contract.py` checks; the opencode adapter translates tool and permission names into `Action` and tool inputs into `ActionFields`. The Harness, step details, task list, window and Conversation use these fields. The Conversation still skips opencode's `execute` tool by name. Osiris's action names (`Action`) and the person's attached images and videos (`Attachment`), with an Engine's refusal of one (`AttachmentRefused`), are its data; an Engine is asked once per question whether it takes its attachments to that Conversation's model, and for each attachment whether it takes it only as stills (opencode: a video), and a question carries notes for the model after the person's words, and the opencode adapter sends them as file parts and reads the pictures a tool gives back (inline `data:` URIs) into `ToolFinished.pictures`; the opencode adapter is in `thoth/engine/adapters/opencode`, split by job: finding its service, reading its event stream, reading its messages, the Engine's calls, translating its model reference, and the starting rules and the Reviewer it writes into opencode's own config; a model's effort level is `ModelRef.variant`, which the adapter sends as given on the session's model when it creates or switches it, and reads back from sessions, answers and messages, and the accounts adapter lists each model's levels from `/api/model`; once per connection the model selection drops a saved level the listed model does not list, leaving it where the list cannot be read or parsed or does not name the model; a chosen default is saved only once the Engine has switched to it; the Engine port and its events are still in `thoth/engine/__init__.py`, and the reader of opencode's config file is still `thoth/engine_config.py`, shared with the tools module's config adapter; it could go in the engine module's domain, but would bring an opencode path into the engine module's public API |
| `ui` (the window) | Partly: the window is the `thoth.ui` package, the only one with GTK, and only the composition root imports it; it reads module data and its Way in Client, with an import contract for the module data; the Program card's, asking's, changes', the history's, the approval card's, the form card's, the admin card's, the proposal card's, the Skills tab's, the connectors page's and the composer's Project button's presenters, and placement, are plain Python whose modules import no GTK, which a contract holds, though the package's `__init__` sets the GTK versions, so their tests run with the GTK tests; a question's pictures are read once through a descriptor that follows no link in the last part of the path and must be a regular file, as the attachment store's `find` does, so a pipe there cannot block the window; the pictures an answer's tools made, named by its changes, are drawn the same way under the answer, at most 320 by 240, and so are the pictures a tool gave back, from its step or its turn; a kept video is checked to be a regular file that is not a link; a video in a question or an answer shows its first frame, which StillReader copies from one open video at a time, and gets a `Gtk.Video` only when it is played, which closes the one played before, as each open video holds about 23 files of the window's 1024; the one playing pauses when it is no longer shown and when the drawer is put away, which only slides and minimises the window; the Program card's, asking's, changes', the composer's attachments', the history's, the approval card's, the form card's, the admin card's, the proposal card's, the Skills tab's, the connectors page's and the composer's Project button's presenters, and placement, are plain Python whose modules import no GTK, which a contract holds, though the package's `__init__` sets the GTK versions, so their tests run with the GTK tests; the Go back dialog only draws the view the changes presenter words, and the sidebar and the delete and New project dialogs only draw the history presenter's views, and the sidebar shows each saved Project, by its saved name and before it has a Conversation, and nothing of a hidden folder; its New project line opens a dialog that takes the folder from the system's folder chooser and creates the Project through the Way in client, and each Project line's more menu removes the Project through the client, with no question, as nothing on disk changes and creating it again shows it with its Conversations; until a new Conversation's first message, a Project button beside the model button reads No project or the Project's name and lists No project, the saved Projects by name and New project…, which opens the same dialog; choosing one starts the new Conversation in that folder through `new_conversation(folder)`, which keeps what is typed, and a Project made there is chosen once the service has saved it; the model button reads the effort level after the model's name in a dim tone, only a level the model lists, and for a model with levels it opens the effort panel (`thoth/ui/effort_panel.py`) instead of the model list: the level in the accent over the model's name, which opens the model list, a reset to Default, and a slider with a dot per level whose knob glides while held and rests on the nearest stop when let go, a key moves it a stop, and either chooses that level once, only where it is not the level kept, the way the model menu chooses a model, leaving the panel open; reset chooses Default the same way, which clears a level the model no longer lists; a model chosen is in play on the Conversation once the Engine has switched to it, in the window and on the service's live Conversation, whose change tells every Screen following it, and one chosen during an answer outlasts that answer's later steps, so the button and the panel show what the next answer uses; the face's words, the panel's level, model, maker, stops, the stop in use, the nearest stop and what a stop chooses come from `thoth/model_menu.py`, and the model list and effort panel share `MODEL_PICKER_CSS` in Theme colours in `thoth/style.py`, loaded after the held rules and before the Skin; the Cinnamon extension's D-Bus calls are one adapter, which the composition root builds; the application (`thoth/ui/app.py`) mostly builds the window's jobs and hands them what they need: the cards, the Canvas and the Conversation panel, the past Conversations, the picker's offers, the Settings tabs' data, the Entry points, the Engine's events and the reactions to its changes, and the restart onto upgraded code are each an object that reads the application through a host protocol or is given callables; it keeps its selection, unnamed draft, footer, and other local view state; presence, unread and live Conversation reads use the client; the window is a socket-backed Screen and imports no Engine adapter or credential state; the service alone registers the admin object and expires requests; it restores outstanding approval and form cards on Engine connection; the other views and presenters are not split yet |
| `bootstrap` (the composition root) | Done: it builds every adapter of the window, the askpass helper and the tool server; the service runtime builder composes the Engine connection, the stand-in connection and the Harness only in the service, on the stand-in Engine until the Engine connects; on each connect the Engine connection gives the Harness the new Engine, wrapped in the logged Engine, and reads the Engine's events through the same wrapper ([Thoth ADR 0005](adr/0005-the-harness-is-built-before-the-engine-connects.md), [Thoth ADR 0006](adr/0006-the-engine-connection-gives-the-harness-its-engine.md)). The window builds no adapter; it builds Look, which watches the Theme for its restyle and makes Osiris's light-or-dark follower from the factory the root gives it; WorkspaceReads in conversations reads the Program catalog and panel details; AnswerWork credits shell commits through the Programs history |
| Thoth service | Partly: `thoth/bootstrap/service.py` runs the service and socket on a GLib loop without GTK, subscribes to the Engine event stream before restoring the running Conversations, loads any other Conversation when a visible Screen shows it, sets the agent environment before Engine startup, and exits with temporary-failure status when an upgrade is ready and no Conversation, Program or socket request is busy; the service command is installed; the service owns `dev.osiris.Harness.Service` with the admin D-Bus object, opens the window for an admin card and expires the card without a Screen; the service sends desktop notices through its Gio application and passes a notice click on to the window's open-conversation; the window connects through the socket only; the installed thoth.service user unit starts at login, restarts whenever the service exits, and leaves the independent Engine running; the service's D-Bus name activates the unit and the window keeps `dev.osiris.Harness`, which activates the window; an idle Screen reloads upgraded Python code, and a newer Screen refused at Hello lets a waiting card stop holding the old service |
| `way_in` | Partly: plain JSON forms of Conversations, turns with their pictures (a picture form of the wrong types is left out, and the asking Screen keeps its own pictures on a turn until the service's copy has them), steps, history entries, cards and changes, with sequence numbers on Conversation snapshots and changes; the remote admin card has only its message and minutes left; the client port and in-process adapter cover asking, history, Go back, card answers and restoration, Program work and changes, models, Providers and media settings, Skills, connectors, saved rules and Auto mode, workspace reads (location, panel, Canvas and Program catalog) from the WorkspaceReads use case, Engine state, Screen presence, live and unread Conversation reads and startup, and Conversation and Program reports, and the live Conversation store applies asking results even with no Screen; the box socket transport accepts only peers of the service user, mode 0600, parses JSON-RPC lines on the GLib main loop, checks Hello and protocol version, and sends notifications; the socket dispatch calls the same client methods; the socket Client implements the client port, keeps its local Conversation projection on the Screen loop, and correlates asking reports by a request token rather than Python object identity; each authenticated connection gets its own Screen identity; showing a Conversation sends a snapshot with its current sequence, followed by ordered changes only to Screens showing it; each change but a streamed word, a tool call or finish, an answer, an approval, a refusal or a delivery carries the new projection so Screens do not repeat the service's domain work, and a Screen applies those to its copy and fetches the Conversation again after a gap; lightweight history status notices reach all Screens; reconnect resets the projection sequence and subscribes again; the reconnecting Socket Client reports an unavailable service or a version mismatch, retains display reads while offline, refreshes its Conversation projection and re-reports presence on reconnect and after Engine recovery; failed synchronization retries the connection; Hello identifies the box and remote socket protocol with unique admin request identities; approval and form answers reserve the current request on the owner loop, and a competing answer returns a conflict; every following Screen receives the card lifecycle; the window uses the reconnecting Socket Client; the service entry point serves both local sockets; the remote listener is never on the box, refuses all admin replies, keeping a file as an attachment and any question that names one (the owner chose that pictures come from the box alone; a picked file is held to the Conversation's folder for every peer), and replaces admin cards with their minutes left before serialization; a terminal Screen without GTK exercises both sockets in CI; the client creates and removes Projects, and the service then sends every Screen a history notice with no session, on which each Screen loads its history again; the client keeps an image or a video the window attaches, by its path on the box; ask, queue and send now carry a question's attachments, which the service replaces with its own kept copies before the Engine sees them |
| Window as a Screen through the Way in | Partly: asks, queues, sends now, takes back, stops, goes back, loads history with statuses, opens Conversations with recorded changes, archives and deletes through the box socket Client; answers approval, form and admin cards through the client; the service restores outstanding cards before the Screen opens a Conversation; receives Conversation, card lifecycle, Program status and asking reports through that client; uses it to try, install and fix Programs and read question changes, and starts prepared Programs locally; reads and changes accounts, models, media settings, Skills, connectors, saved rules and Auto mode through the client; reads the location, panel, Canvas and Engine state through the client; starts the connection, reports presence and reads live and unread Conversations through the client; the Screen imports only domain data and the Way in |
| Terminal Screen through the Way in | Done: lists, reads, watches, asks, stops and answers approval and form cards on either socket; the suite closes and kills an actual GTK Screen while the fake Engine continues, verifies matching reports on both sockets and checks service-owned credential access |
| `packaging` (build and setup) | Not yet |
| The report ports | Partly: the Engine's events reach the window through the conversations module's report port, and a Program's status through the programs module's, each by the GLib adapter; the other modules have no report port yet, and the window's other hops to the main loop still call GLib directly, with Engine state delivered through the Way in instead |
| Import contracts for GTK, processes, HTTP, MCP and Osiris's packages | Done, the window too; it imports nothing of Osiris's apps, setup or features: the composition root gives it Osiris's GTK helpers, terminal colours and Programs |
| Import contracts for modules and layers | Done, for `thoth/` only: the eight modules are packages and the contracts hold them; the Screen import test checks the public data names and forbids module use cases and ports |
| Checks over every folder | Done: ruff, ruff format, mypy strict and vulture over every folder, with mypy-baseline empty |
| Size limits | Done: complexity 10, statements 50, branches 12, arguments 5 and returns 6 over every folder |
| No switched-off check without a reason | Done: noqaexplain in CI |
| Code analysis: pyscn, complexipy, diff-cover, wily | Done |
| No copied code | Done: none over pyscn's 80 percent threshold, and CI fails on one |

The diagram below shows the code on 2026-12-02, when this design was
written. The window was outside the checks and had one 1,927-line file.
The core under it was 40 flat modules and two code packages, `apps` and
`media`. The dashed line is the window using Osiris's
packages directly, past the core and its import rules.

![Thoth's code as it was on 2026-12-02](architecture/today.svg)

## The shape

![Thoth's target shape: the composition root, the window, eight modules, the Osiris package and what is outside](architecture/modules.svg)

Thoth is one package cut into modules by domain, running in two processes.
The Thoth service owns the Conversations, Harness, permissions, Thoth log
and Engine connection. It runs without a window. The GTK window is a Screen
that connects to it through the Way in. Each module owns its data. Another
module uses it only through the names its `__init__.py` exports.

| Module | What it owns |
|---|---|
| `conversations` | Conversations, their questions and answers (`Turn` in the code), the steps of an answer, history, unread, notices, the context window |
| `programs` | Programs as Thoth builds them: changes, Go back, review, asking the Reviewer (each Engine adapter writes the Reviewer into its own config) |
| `permissions` | Permission rules, saved rules, Auto mode, approvals, admin password requests |
| `tools` | Thoth's own tool servers, connectors, Skills and Skill proposals |
| `accounts` | Providers, signing in, the Accounts router, the Default and Fallback models, the model menu, Usage |
| `media` | Media providers, Image models, pictures, stills of a video, the daily limit |
| `log` | The Thoth log, and the Osiris tools' record read with it |
| `engine` | The Engine port and its events, models, the Engine router, the Engine adapters |

Outside the modules:

- **`ui`:** the window. GTK views, presenters, the Theme's colours and the
  Skin, placement, and the Entry points over D-Bus. The Cinnamon extension and
  applet and the askpass helper go with it.
- **`way_in`:** the client port used by Screens and its adapters. The service
  accepts calls and sends changes over the Way in. JSON forms live here, not
  in the domain modules.
- **`bootstrap`:** the composition root, and the Engine connection that
  reconnects.
- **`packaging`:** builds and sets up the package (`packaging/` and
  `provision/` today). Not part of the running app, but held to the same
  checks.

The modules have an order, so the module graph has no cycles. A module may
use the modules below it. `|` marks modules that may not use each other.

```
conversations
programs | permissions | tools | accounts
media | log | engine
```

## Layers in a module

![The Engine module from the inside: the composition root, the Engine router, the Engine port, three adapters and the domain](architecture/engine-module.svg)

The drawing shows who uses whom. The import order of the layers is below.

Each module has up to four layers, and only the ones it needs:

- **`application`:** the use cases, such as Ask, Stop, Go back and Answer an
  approval. A use case takes ports in its constructor and reports what changed
  through its module's report port. No GTK, no I/O.
- **`ports`:** Protocols for what a use case needs from outside: the Engine,
  files, the clock, another module's API.
- **`domain`:** the data and the rules: Conversation, `Turn`, Permission rules,
  Image model. Frozen dataclasses and plain functions, no I/O.
- **`adapters`:** the real implementations of the ports: opencode over HTTP,
  FAL, files on disk.

The import order, top to bottom, is `adapters > application > ports > domain`.
A layer may import only the layers below it.
[Thoth ADR 0001](adr/0001-a-modular-monolith-with-layers-in-each-module.md)
says why adapters are at the top.

## Dependency injection

- A class gets what it needs as constructor arguments, typed as ports. It never
  builds an adapter, reads a global or looks one up.
- Only `bootstrap` builds adapters. It builds each one once and passes it in.
- Tests build the same objects with fakes, through the same constructors.
- An object per Conversation is made by a factory function that `bootstrap`
  passes in.
- When the Engine reconnects, the Engine connection gives the Harness the new
  adapter, wrapped in the logged Engine, and the Harness keeps the
  Conversations it follows; nothing is rebuilt ([Thoth ADR
  0006](adr/0006-the-engine-connection-gives-the-harness-its-engine.md)). If the service restarted, which the
  connection says, the Harness forgets what died with it: answers under way,
  actions held for the person and the tool servers ([Thoth ADR
  0004](adr/0004-the-harness-is-told-of-a-reconnect.md)).
- Until the Engine connects, a not-connected Engine stands in (Null Object,
  under Patterns), and the Harness holds a question until the first connect
  ([Thoth ADR 0005](adr/0005-the-harness-is-built-before-the-engine-connects.md)).
- Ask reports a new Conversation's ID before it sends its first question to
  the Engine, so the window can route the answer as it arrives. QuestionSequence
  sends the questions from each Conversation in order, including those asked
  while the first ID is still on its way. The Harness also orders questions
  that reach it from different Conversations.

There is no IoC container.
[Thoth ADR 0002](adr/0002-dependency-injection-by-hand.md) says why, and when
to look again.

## How the window hears about changes

- Each module has a report port. A use case reports changes through it, and
  never calls the window. Today the conversations and programs modules have
  one. The Hearing use case takes each Engine event through the Harness and
  reports what the Harness makes of it, and ProgramJobs reports each change
  of a Program card's status.
- Each job that reacts to a change is its own subscriber. In the service
  LiveConversations applies each Engine change to the Conversation it
  names. AnswerWork records commands and the ended answer, including Program
  changes, proposals and its Project, then reports AnswerRecorded.
  ConversationNotices decides unread and notices from ScreenPresence; DesktopNotices uses the existing Gio notification backend in the service.
  In the Screen, EngineReactions handles drawing and the web page. It draws
  streamed words together, waiting four times as long as the last such draw and its
  layout took, at least 50 ms and at most a second, and every other change at once. A
  Conversation left off screen stays in the conversations module.
- A GLib adapter passes each report to the owner loop. Engine I/O and Hearing run on the Engine stream worker; the loop applies the reported changes. EngineServiceEvents reports connection state through the same GLib adapter.
- The Way in carries reports as JSON-RPC 2.0 notifications, with one JSON
  message per line. Calls get responses. Each connected Screen subscribes to
  the Conversation it shows. The service sends a snapshot before the changes
  and removes the subscription and presence when that Screen disconnects.
  The window uses a socket Client for
  Conversation, card, Program, account, media, tool and workspace calls.
  The local admin helper asks the admin object on the service's own D-Bus
  name, `dev.osiris.Harness.Service`. The window keeps `dev.osiris.Harness`,
  whose activation entry starts it on demand; the service passes a notice
  click on to it. Each second the service closes an admin card that has
  expired or whose sudo has gone. The end of an answer does not close it,
  because the Engine can move a slow command to the background and end
  the answer while the sudo still waits.
  Approval and form replies are claimed on the owner loop, and
  an admin reply names its individual request. A competing Screen gets
  "answered on another screen"; successful replies close the card on all
  subscribed Screens. After recovering live history, the service asks the
  Engine for the approvals and forms still waiting in its running Conversations.
  The active list checks the Engine's ownership marker, independent of the
  bounded history list, so an archived active Conversation also recovers.
  An active child counts toward its root Conversation. The adapter reads
  permissions by session because a Conversation can move between folders.
  Each card belongs to the root, but only the requesting session can take
  the reply. The Harness keeps that address off the Screen and uses it for
  both the person's answer and Auto mode.
  A child can outlive the parent's answer. The card carries a child flag
  so it stays open when that answer ends and follows the next question.
  Repeated request identities from the stream do not reopen the cards. If
  an approval reply fails, the service reads the Engine's pending requests
  again and reopens the card if it still waits. Reconnect can recover one
  if that read also fails. A form reply that fails on its way is treated
  the same: the service reads the Engine's pending forms and reopens the
  card only if the Engine still waits on it.
  The Screen starts prepared Programs and opens local pages.
  If the service is unavailable, the Screen retains its draft and last
  display data, and the Client reconnects. The Engine connection stays in
  the service.
- The service uses a GLib main loop without GTK. Its `thoth.service` user
  unit runs `/usr/bin/thoth-service` and restarts it whenever it exits. The Cinnamon
  autostart starts the unit with systemctl before starting the Screen. The
  unit stops only Thoth, not the independent Engine. On an upgrade, the
  service restarts when its work ends, or, once a newer Screen on the box
  is refused at Hello, when only approval and form cards still wait, as the
  Engine asks them again. An admin password card still holds it, as sudo's
  helper waits on the service itself.
  A Screen waits for its own pending calls and then replaces its
  interpreter. The window keeps `dev.osiris.Harness`, which the Cinnamon
  placement extension recognises.
- The Way in accepts connections through `box.sock` and `remote.sock` under
  `$XDG_RUNTIME_DIR/osiris/harness/` with mode `0600`. The box socket checks
  the peer's user. The `remote.sock` counts every connection as
  not on the box. Hello checks the version.
  See [Thoth ADR 0007](adr/0007-the-way-in-is-json-rpc-on-local-sockets.md).

## Extension points

| Extension point | Port | Today | Known next |
|---|---|---|---|
| Engine | Engine, Accounts | opencode | Claude Code, Antigravity |
| Media provider | ImageMaker, ModelCatalog | FAL | none planned |
| Skin | a CSS file | Bubbles, Transcript, Studio | more Skins |
| Tool server | an MCP command | the Osiris tools, Thoth's own tools | the person's connectors |

Engines register in `bootstrap` under a name, in a typed registry
(`bootstrap/engines.py`). Media providers are to do the same once there is a
second; FAL, the only one, is built directly. Skins and tool servers are data,
read from files. What a person adds arrives as MCP servers and Skill files.
[Thoth ADR 0003](adr/0003-extension-points-are-typed-registries.md) says why
there is no plugin API.

## Patterns

A pattern is used only where it solves a problem the code has, or one a
planned feature brings.

**Structural**

| Pattern | Where | Why |
|---|---|---|
| Adapter, as an anti-corruption layer | Each Engine adapter | The adapter translates the Engine's names into Osiris's action names, and its tool inputs into Osiris's action fields, so the rest of Thoth never sees an Engine's own words. |
| Facade | Each module's `__init__.py` | Other modules see a small public API, not the module's insides. |
| Proxy | The Engine router, the Accounts router | Each router implements its own port (`Engine` or `Accounts`) and passes each call to the right Engine, so nothing above it changes when an Engine is added. |
| Decorator | Logging, the daily picture limit, the Fallback model | A wrapper adds the behaviour to any Engine or image maker, so a new one gets it with no extra code. |
| Composite | The Thoth log | It reads the Thoth log and the Osiris tools' record as one. |

**Behavioural**

| Pattern | Where | Why |
|---|---|---|
| Observer | The report ports | The ports are the seam for the Way in. |
| State | An answer's state, a Conversation's status, the status on a Program's card | A small state machine allows only the moves that make sense, and tests can list them. |
| Strategy | How a request is answered | Asking the person and Auto mode are two policies behind one port, with no `if auto_mode` checks. |
| Command | Ask, Stop, Go back, Answer an approval | Each use case is a command. Commands that share one state, such as Try, Install and Fix on a Program's card, are methods of one object that holds it. Queued messages are a command queue. |
| Null Object | No Engine yet | A not-connected Engine and Accounts list nothing, do nothing and refuse what needs a service until the real ones connect, so no code checks for `None`. |

**Domain and application**

| Pattern | Where | Why |
|---|---|---|
| Value Object | All domain data | Frozen dataclasses: compared by value, never changed in place. |
| Domain events | Engine events, after translation | The application layer reacts to them, and the report ports carry the result out. |
| Repository | Thoth's own small files: settings, saved rules, unread, titles, archive | One port per kind of file, a file adapter, and an in-memory fake for tests. |
| Registry and Factory | Engines, objects per Conversation | Engines register by name. A factory makes what each Conversation needs. |
| Presentation Model | Presenters in `ui` | The presenter is plain Python, and the GTK view only binds to it, so the window's logic is tested without drawing. While the `thoth.ui` package sets the GTK versions, a presenter's test runs with the GTK tests. |

**Not used**

- Base classes and Template Method. Thoth uses composition, not inheritance.
- An event bus or Mediator. It hides who listens to what.
- A Service Locator. Osiris ADR 0003 rules it out.
- Abstract Factory and Builder. Nothing in Thoth needs them.
- Visitor over events. `match` on frozen dataclasses does it, and mypy checks
  that every case is handled.

## Rules CI will enforce

These are the target. The "Where we are" table says which ones CI enforces
today.

- **Import contracts** (`.importlinter`):
  - the layers in each module, and the order of the modules;
  - the public API of each module;
  - only `bootstrap` imports adapters;
  - the window imports no Thoth adapter;
  - GTK only in `ui`;
  - processes and HTTP only through Osiris's adapters;
  - MCP only in Thoth's tool servers;
  - Osiris's packages only from the list Thoth may use.

  A contract names the modules a rule is for, or the modules that may import
  a package, so it needs no list of exceptions. Thoth may reach `subprocess`
  and `http` only through Osiris's adapters, which import them themselves;
  Osiris's own contracts keep the rest of Osiris from importing them. The tool
  servers may use Osiris's apps, so a second contract follows every chain from
  them, and what they may use cannot lead them to GTK or Osiris's features.
- **Checks over every folder:** ruff, ruff format, mypy strict, vulture and
  pytest with coverage. No folder is excluded.
- **Size limits:** complexity 10, statements 50, branches 12, arguments 5 and
  returns 6 per function, in ruff.
- **No switched-off check without a reason:** every `noqa`, `type: ignore` and
  `pragma: no cover` has its reason on the nearest non-blank line above, after
  `# Why:`, in at least 10 characters. noqaexplain fails CI on one without. It
  reads only that one line, so a reason must fit on it. It finds waivers by
  text. The fragments in pyproject cover every spacing and the usual cases.
  Mixed case such as `nOqa` or `noQA` gets past it, so review still looks, and
  a reason line that names a waiver needs a reason itself. A rule that does
  not apply to a whole file goes in ruff's per-file exceptions, with the
  reason beside it.
- **No copied code:** pyscn reports code over 80 percent like other code,
  and CI fails on any it finds.
- **Code analysis** by maintained tools, never a script of our own:
  - pyscn fails CI on dead code, a dependency cycle or a clone. It also
    reports a health score, coupling (CBO), cohesion (LCOM4) and
    dependency-injection findings, in the job summary and an HTML artifact.
  - complexipy fails CI on any function over cognitive complexity 15.
  - diff-cover fails a PR whose changed lines are under 90 percent covered.
    It sees what coverage measures, which is `thoth/` except `thoth/apps/`,
    and git's copy detection lets it see a moved file as moved.
  - coverage itself fails under 98 percent for `thoth/` except `thoth/apps/`
    and the window. The window, `thoth/ui/`, has its own floor of 88 percent,
    its level when it became a package, and it goes up as the window's logic
    moves into tested presenters.
  - wily shows each changed file's maintainability index, complexity and
    Halstead effort before and after a PR, for reading in review.
- **Not used:** limits on lines per file or public methods per class. Line
  counts say little about quality, and pyscn's coupling and cohesion measure
  class design directly.

## How to

### Add an Engine

1. Write the adapter's tests first, against a fake of its service, as
   `tests/test_opencode.py` does with Osiris's fake HTTP client, and see them
   fail. Add it to `tests/test_ports.py`, which checks that it has the
   `Engine` port's calls; mypy checks it has every port of `ConnectedEngine`,
   the ones the window uses, where its connector builds a `Connected`.
2. Put it in a package under `thoth/engine/adapters/`, split by job as
   `opencode` is: finding its service, reading its events, reading its
   messages, the Engine's calls, and any config it writes into the Engine's
   own files. Translate its tool names into Osiris's action names inside the
   adapter; a name it cannot translate passes through as it is, and a request
   the Engine's own rules ask about reaches the Harness under that name and
   is answered like any other.
3. If it has its own Providers, put an `Accounts` adapter in
   `thoth/accounts/adapters/`, and add it to `tests/test_ports.py`. The engine
   module sits below accounts, so the Engine adapter may not use the accounts
   module's types.
4. Write its connector in `bootstrap`, as `bootstrap/opencode.py` is: on each
   connect it finds the service and gives back a `Connected`. Register it by
   name in `ENGINES` in `bootstrap/engines.py`, and name it in `ENGINE` in
   `bootstrap/main.py` to rent it.
5. Nothing more for the Thoth log: the Engine connection wraps every Engine
   in the logged Engine ([Thoth ADR
   0006](adr/0006-the-engine-connection-gives-the-harness-its-engine.md)).
6. Update the extension points table above.

### Add a use case

1. Write its test first, with fakes of its ports, and see it fail.
2. Put it in the `application` layer of the module that owns the data.
3. Take every dependency as a constructor argument, typed as a port. A use
   case that reads the Engine connected now takes its Engine port per call,
   as the Engine changes on each connect.
4. Report what changed through the module's report port.
5. Build it in `bootstrap`.

### Add a view

1. Write the presenter's test first, as plain Python, and see it fail.
2. Write a presenter in `ui` that turns use case reports into a view model.
   No GTK in it.
3. Write the GTK view in its own file, test first, headless under Xvfb. It
   binds to the presenter and passes input to use cases. It decides nothing.

## The diagrams

The diagrams are SVG files in [`architecture/`](architecture/). Edit them as
text, and keep their colours:

- grey for structure;
- purple for Thoth's own layers;
- teal for ports, adapters and Osiris;
- pink for the window;
- coral for code that breaks a rule.
