# Code review improvements

What the `code-review` agent can do better. Each point comes from a real review, with what happened. Nothing here is decided: it is a list to work from.

How it is made: the same change gets two reviews, one from `code-review` and one from a second AI reviewer that reads only the diff. Then both are compared with what was true.

## Points

### 1. Check that a test fails when the code is wrong

- **What happened:** two new tests passed without checking what their names said. In Swift, a trailing closure went to another parameter, so the test double never did its part. The first review did not notice. In the second one, the prompt asked if each test checks the behavior. The agent then broke the code on purpose in a copy, and found one fix that did nothing and two failures that no test saw.
- **Idea:** make this a step of the agent, and not something that the caller has to ask for. For each new test that protects against a bug, name the change in the code that would make it fail. For the important ones, try it in a copy outside the repo.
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

Points 1 and 4 run changed code in a copy, so step 7 of the agent changes too: today it says not to run tests in PR mode, and not to change files to get checks running.

## What it does well

Keep these when the agent changes:

- It runs things in a copy: fake programs that write down their arguments, two real fetches at once, a clock that moves. Most of the bugs that only it found came from there.
- It says what it did not check.

## Reviews compared

"Found" counts the real problems, and "only" the ones that the other did not see. Comments that break the comment rules are not counted.

| Change | `code-review` | Second reviewer |
|---|---|---|
| Background fetch in a macOS git app, first version | 7 found, 5 only, 4 min | 4 found, 2 only, less than 2 min |
| The same change, after the fixes | 7 found, 4 only, 5 min | 3 found, 0 only, about 2 min |
