# Thoth glossary

Thoth's own words, and the rules that hold them together. Use each word as
defined here in code, docs and commits. "Avoid" lists words that would mean
something else. Older code and paths call Thoth the Harness (`HarnessLog`,
`apps/harness/`, `dev.osiris.Harness`); renaming them is planned. The desktop's
words (Theme, Skin, Wallpaper and the rest) are in the
[Osiris glossary](https://github.com/alexanderwanyoike/osiris/blob/dev/docs/CONTEXT.md).

## Thoth

| Word | Meaning | Avoid |
|---|---|---|
| **Thoth** | The agentic development environment built into Osiris: the Conversations, the Canvas, the permissions, the tools and what it builds, around an agent loop it rents from the Engine. The person sees it called **Osiris**. | Harness (the old name), assistant, agent, copilot |
| **Screen** | Anything that shows Thoth to the person through the Way in. | |
| **Way in** | The one way a Screen talks to the Thoth service. | |
| **Engine** | What Thoth rents for model access and the agent loop; opencode first (ADR 0015). | backend |
| **Provider** | A company whose models the Engine reaches with the person's own account, such as ChatGPT. | subscription, backend |
| **Media provider** | A service that makes pictures on the person's own key, apart from the Engine. FAL first. | |
| **Embed** | A picture or a video an answer names, shown in the answer from its file, or from its https address once the person allowed its site. | media (the Media provider's word), attachment (what the person sends) |
| **Image model** | A model a Media provider offers, read from its live catalog. | |
| **Default model** / **Fallback model** | The model used unless told otherwise, and the one used when it cannot answer. | |
| **Effort level** | How hard a model works on an answer, where its Provider offers a choice, such as low or high. Default leaves it to the Provider. Chosen with the model and kept per Conversation like it. opencode calls it a variant, and `ModelRef.variant` keeps its name. | reasoning effort, thinking budget |
| **Usage** | How much of a Provider's allowance is spent and when it resets. | quota, credits |
| **Entry point** | A place that opens Thoth with what the person is looking at attached: a key, the panel button, a file, the terminal. | trigger |
| **Compact** / **Expanded** | Thoth's one surface when narrow (the Conversation alone) and when wide (Conversations, the Conversation and the Canvas). | bar, drawer, panel (Cinnamon's word) |
| **Canvas** | The part of Expanded that shows whatever a Conversation is making or looking at. | artifact, preview pane |
| **Conversation** | A run of questions and answers, held by the Engine as one of its sessions. | session (the Engine's word), thread, chat |
| **Attachment** | An image or a video the person adds to a question by pasting, dropping or picking it. Thoth keeps its own copy in its data, never in the Project. | upload, file (for this) |
| **Project** | A folder the person works in, or its git root, as the Engine defines it. Its instructions are its AGENTS.md. A Project is either created by the person, with a name and a folder they chose, or found from the folder a Conversation or Program ran in. | workspace |
| **Action** | What the model does, named by Osiris: read, edit, list, find, search, fetch, search the web, run a command and the rest. Each Engine's adapter translates its own tool names into these, and fills each action's fields (its command, path, edit and the rest) from the tool's input; Osiris's own tools keep their names (Osiris ADR 0021). | tool name (the Engine's word) |
| **Action tier** | How far an Osiris tool reaches: a look, or an undoable change. A hint; the Permission rules decide. | permission level |
| **Permission rules** | The Engine's rules that allow, ask about or deny each action. The last match wins. | policy |
| **Auto mode** | The person's choice to allow whatever the Permission rules ask about. Shown as **Allow everything**. Deny rules and sudo still hold. | yolo |
| **Admin password card** | Where Thoth asks for the administrator password when a command uses sudo. | sudo prompt |
| **Form card** | Where Thoth asks the person what the model needs to know before it goes on. | question card |
| **Thoth log** | The kept record of everything sent to a model and every action taken. What the Osiris tools do is kept in their own record and read as part of it. | history (for this), audit trail |
| **Thoth memory** | What Thoth has learned about the person, as lines they can edit. | profile |
| **Program** | Anything Thoth builds for the person to keep, installed and shared as one thing: an app, a script, a command, a website, a new tool. | app (for all of these), plugin |
| **Program manifest** | What a Program is, what it may touch and how it runs, read before install. | metadata |
| **Skill** | Instructions for how Thoth goes about a kind of task. Not a Program. | prompt |
| **Reviewer** | The Engine subagent that reviews a change to a Program before it is called done: read-only, answers pass, partial or fail. | checker |

## Rules


- There is one Thoth, on one Engine at a time. Every Entry point opens it with
  one history and one set of permissions.
- It acts only when asked and watches nothing. Nothing reaches a model that the
  person cannot see first.
- A look just happens, an undoable change happens without asking, and anything
  else asks first. It never empties or bypasses the Trash.
- A Conversation belongs to at most one Project, taken from the Entry point that
  opened it or from the person's choice before the first message. One with none
  takes the Project of the first Program it creates or changes.
- A Project the person creates shows before it has a Conversation, and may
  have a name other than its folder's. Removing a Project hides its folder and
  that folder's Conversations; it never touches the folder. Creating a Project
  on the same folder shows them again.
- Only the person starts a new Conversation or resizes Thoth. Expanded, it
  covers the dock like any window, and the dock hides until the pointer reaches
  it.
- The Canvas shows code for reading; editing happens in the code editor Osiris
  ships (ADR 0016).
- Deleting a Conversation erases it from the Engine, the Thoth log and the
  Osiris tools' record, and asks first. What it did stays done.
- The admin password goes to sudo only: never to a model, the log or a file.
  Every command asks again.
- The Default and Fallback models are settings, never code. Thoth falls
  back only when the default cannot answer, and says so. The Provider, model and
  Usage in play are always visible, and the Thoth log records which model
  answered each request. Usage is shown as the Provider reports it, never
  estimated; a limit it does not report is shown once hit, until it lifts.
- Everything that shapes Thoth (instructions, Thoth memory, permissions,
  models, Entry points) is plain text the person can read and edit. Thoth
  asks first before changing any of it.

