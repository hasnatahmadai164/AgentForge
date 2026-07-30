# 07. Reflection Loop with LangGraph

A reflection agent writes a draft, lets a critic read it, and revises until the critic is happy or a round limit is reached. Finish the graph. The model is injected, so the tests use the fake model from `agentforge.llm.fake`.

## Your task

Open `ex_reflection_loop.py` and replace every `raise NotImplementedError` with a working implementation. Do not edit the test file.

## Check your work

```bash
pytest exercises/07_reflection_loop -q
```

Run it before you start to see every test fail, then work through them one at a time.

## Hints

- The critic replies exactly `APPROVED` when the draft is good. Any other reply is feedback to use in the next revision.
- Put the decision in a node or a small routing function that only reads state, and keep the loop bounded by `max_rounds`.
- Every revise step increments `rounds`. After the last allowed round the graph must stop even if the critic is still unhappy.
- Look at `advanced_ai_agents/03_reflection_agent` if you get stuck, it solves a bigger version.

## When you are done

Compare your version with `exercises/solutions/07_reflection_loop/ex_reflection_loop.py`. Yours does not have to match, it has to pass. If the two differ, think about which one is easier to read.
