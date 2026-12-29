# Code review improvements

What the `code-review` agent can do better. Each point comes from a real review, with what happened. Nothing here is decided: it is a list to work from.

How it is made: the same change gets two reviews, one from `code-review` and one from a second AI reviewer that reads only the diff. Then both are compared with what was true.

## Points

### 1. Check that a test fails when the code is wrong

- **What happened:** two new tests passed without checking what their names said. In Swift, a trailing closure went to another parameter, so the test double never did its part. The first review did not notice. In the second one, the prompt asked if each test checks the behavior. The agent then broke the code on purpose in a copy, and found one fix that did nothing and two failures that no test saw.
- **Idea:** make this a step of the agent, and not something that the caller has to ask for. For each new test that protects against a bug, name the change in the code that would make it fail. For the important ones, try it in a copy outside the repo.
- **Also seen:** in a later review the agent did this without being asked, and listed six conditions that no test noticed when they were broken. One of them could never decide anything, so the right fix was to delete it and not to test it. Before the report asks for a test, look for an input where the condition matters. If there is none, say that it can go.
- **Where:** "Tests and testability" and step 6 in [the agent](agents/code-review.md).

### 2. Ask what an action undoes when it runs by itself

- **What happened:** a new background fetch brought back a tag that the person had deleted only on their computer. The code was there in the first review, and neither reviewer saw it. Both found it in the second one.
- **Idea:** when something that a person started before now runs by itself or more often, list what they can delete, rename or cancel, and check that it does not come back.
- **Where:** step 4, "Trace the blast radius".

### 3. Give a severity to each finding, also outside the reviewed commits

- **What happened:** the deleted tag was at the end of the report, as a question with no severity. Two fetches at the same time failed in 5 of 5 tries, and that was a suggestion with "small effect". The second reviewer called both of them major, and both were fixed.
- **Idea:** a failure that was reproduced and that nobody tells the person about is at least 🟠. What is found in the rest of the branch gets a severity too.
- **Where:** "Severity" and "Report format".

### 4. Try a suggested fix against the cases next to it

- **What happened:** the fix suggested for a clock that goes back would try again without a pause while the repo was busy. This was seen by reading the code, and not by running it. Another fix said "not compiled".
- **Idea:** before a diff goes in the report, run the tests of that file with it in a copy. If that is not possible, describe the fix in words.
- **Where:** step 6, "Prove it before you report it".

### 5. Look for the other ways to the same serious failure

- **What happened:** the agent proved that a comment could go to the server twice, when the person left the screen during a send. The second reviewer found another way to the same failure: a short moment, after the send, when the button worked again. The agent did not look for it.
- **Idea:** after a 🔴 or a 🟠, name the bad result, and list every path that reaches it before the report.
- **Also seen:** in the undo of a git app, the agent tried thousands of single undos in two rounds. Only the second reviewer saw that some steps, one after another, left the undo of a stash refused for ever, with all the older steps behind it. For something with a history, such as undo, a queue or a sync, try what the person does between two steps, and check that a step that refuses does not block the others.
- **Where:** step 4, "Trace the blast radius".

### 6. Read the words and the empty and failed states as the person

- **What happened:** in a list of old branches, only the second reviewer saw an error screen with no reason and no next step, and help texts with words of git. In a page of settings, only it saw that a refused change did not say that nothing was saved.
- **Idea:** for each new screen, read its texts, and its empty, loading and failed states. An error says what happened, what did not change and what to do next.
- **Where:** a new question in the checks of the code.

### 7. Look for assertions that accept too much

- **What happened:** a test accepted two different results, and another one took any error of a kind. Only the second reviewer saw them.
- **Idea:** for each new assertion, ask which wrong result would still pass.
- **Also seen:** the same in the test of a skipped git hook. It passed with any error, so it did not show that the hook was what stopped the commit.
- **Where:** "Tests and testability", next to point 1.

### 8. Read every file of the diff, or name the ones left out

- **What happened:** a change to the commit box of a git app also changed its web prototype. The agent left the prototype out by its own choice. Only the second reviewer saw that a new style there had the same name as an older one, and broke another view. When the next prompt asked for every file, the agent found three more differences between the prototype and the app.
- **Idea:** list the files of the diff at the start, and mark each one as read or left out, with the reason. A prototype, a page or a document can be wrong too.
- **Where:** the step that reads the diff, and "Report format".

Points 1 and 4 run changed code in a copy, so step 7 of the agent changes too: today it says not to run tests in PR mode, and not to change files to get checks running.

## What it does well

Keep these when the agent changes:

- It runs things in a copy: fake programs that write down their arguments, two real fetches at once, a clock that moves. Most of the bugs that only it found came from there.
- It writes small programs for what the diff cannot show. One showed that a localized text lost the signs of its Markdown. Another showed that an animation moved the text of a card and not the card. The second reviewer read the same lines and said nothing.
- It follows a cause to its other callers. A list of names lost the space at the start of the first one. The change fixed that in one place, and the agent found the same cause in older code, where it lost a person's work.
- It tries random cases when the risk is lost work: 699 repos with mixed edits, links, deleted files and strange names.
- It says what it did not check.

## Reviews compared

"Found" counts the real problems, and "only" the ones that the other did not see. Comments that break the comment rules are not counted. More changes had two reviews, but their problems were not counted one by one, or each reviewer saw a different version, so they are not here.

| Change | `code-review` | Second reviewer |
|---|---|---|
| Background fetch in a macOS git app, first version | 7 found, 5 only, 4 min | 4 found, 2 only, less than 2 min |
| The same change, after the fixes | 7 found, 4 only, 5 min | 3 found, 0 only, about 2 min |
| Cleaning up several branches, first version | 9 found, 5 only | 9 found, 5 only |
| The same change, after the fixes | 5 found, 3 only, 5 min | 4 found, 2 only, less than 3 min |
| Conversation of a pull request, first version | 8 found, 6 only, 4 min | 7 found, 5 only, less than 3 min |
| Shared motions of an app, and a script that checks them | 6 found, 5 only, 3 min | 1 found, 0 only, less than 2 min |
| More options in the commit box of a git app, first version | 9 found, 5 only | 8 found, 4 only |
