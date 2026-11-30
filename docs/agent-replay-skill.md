Yes. In fact, I think a "Skill Replay" Skill is a great candidate if you are building AI Agents.

The idea is:

Agent Execution

       ↓

Capture Trace

       ↓

Replay Skill

       ↓

Generate Playwright Test

       ↓

Validate Result

Skill Concept

Name:

ReplaySkill

Purpose:

Reproduce and verify an Agent's skill execution

using Playwright.

Input:

{

  "sessionId": "abc123",

  "trace": [

    {

      "tool": "search\_product",

      "args": {

        "keyword": "iphone"

      }

    }

  ]

}

Output:

{

  "status": "passed",

  "stepsExecuted": 1,

  "screenshots": [

    "search-result.png"

  ]

}

Architecture

┌─────────────┐

│ Agent       │

└──────┬──────┘

       │

       ▼

┌─────────────┐

│ TraceSkill  │

└──────┬──────┘

       │

       ▼

 trace.json

       │

       ▼

┌─────────────┐

│ ReplaySkill │

└──────┬──────┘

       │

       ▼

 Playwright

       │

       ▼

 Validation

Semantic Kernel Skill Example

If you use Semantic Kernel:

from semantic_kernel.functions import kernel_function

class ReplaySkill:

    @kernel\_function(

        description="Replay a skill execution trace"

    )

    async def replay(

        self,

        trace\_file: str

    ):

        pass

Agent can invoke:

Replay the checkout flow from trace 123

and automatically trigger:

ReplaySkill.replay()

Trace Schema

I would recommend defining a standard format:

{

  "traceId": "trace-001",

  "startTime": "2026-11-29T10:00:00Z",

  "steps": [

    {

      "tool": "login",

      "args": {

        "user": "demo"

      }

    },

    {

      "tool": "search",

      "args": {

        "keyword": "iphone"

      }

    }

  ]

}

This makes replay deterministic.

Playwright Mapping Layer

Each Skill maps to a Playwright implementation.

export const skillRegistry = {

  login: loginSkill,

  search: searchSkill,

  checkout: checkoutSkill

};

Example:

export async function searchSkill(

  page,

  args

) {

  await page.fill(

      '#keyword',

      args.keyword

  );

  await [page.click](http://page.click)('#search');

  await page.waitForLoadState(

      'networkidle'

  );

}

Generic Runner

for (const step of trace.steps) {

    const skill =

      skillRegistry\[step.tool\];

    await skill(

        page,

        step.args

    );

}

Now any agent trace can be replayed.

Screenshot Validation

After each step:

await page.screenshot({

    path: `step-${index}.png`

});

Result:

screenshots/

├── step-1.png

├── step-2.png

├── step-3.png

Useful for regression testing.

AI-Powered Assertions

You can extend the skill with another AI verification phase:

{

  "expectedOutcome":

  "Product list should show iPhone results"

}

ReplaySkill:

1. Execute trace

2. Take screenshot

3. Send screenshot to VLM

4. Verify expectation

Result:

{

  "status": "passed",

  "confidence": 0.96

}

This is essentially how many modern AI UI testing frameworks work.

Even Better: Auto-Generate the Playwright Test

Instead of only replaying:

Trace

     ↓

ReplaySkill

     ↓

Generate Playwright Spec

Output:

test(

  'search product flow',

  async ({ page }) =&gt; {

    await login(page);

    await page.fill(

      '#keyword',

      'iphone'

    );

    await [page.click](http://page.click)(

      '#search'

    );

    await expect(

      page.locator('.product')

    ).toBeVisible();

});

and save it as:

generated/

└── trace-001.spec.ts

For Your AWS + Next.js + Python Agent Project

Given your architecture:

Next.js

   ↓

Python API

   ↓

Agent

   ↓

Tools

   ↓

AWS

I would create these skills:

TraceCaptureSkill

ReplaySkill

PlaywrightGenerationSkill

VisualValidationSkill

RegressionComparisonSkill

Workflow:

Agent Run

    ↓

Capture Trace

    ↓

Generate Playwright Test

    ↓

Run Playwright

    ↓

Compare Result

    ↓

CI/CD Report

This becomes an AI Agent Testing Framework, and it's a very practical way to continuously validate agent behavior as prompts, tools, or models evolve.



&nbsp;

If you're building a Playwright Replay Skill, the ideal user experience should be as simple as this:

Agent Run

   ↓

Capture Trace

   ↓

Generate Replay

   ↓

Execute Replay

   ↓

Validate Results

Here's a practical implementation.

Step 1: Capture Agent Execution

Suppose your agent executes:

await login()

await search_product("iphone")

await create_order()

Capture every tool call into a trace file:

{

  "traceId": "trace-001",

  "steps": [

    {

      "tool": "login",

      "args": {}

    },

    {

      "tool": "search\_product",

      "args": {

        "keyword": "iphone"

      }

    },

    {

      "tool": "create\_order",

      "args": {}

    }

  ]

}

Save as:

traces/trace-001.json

Step 2: Create a Skill Registry

Every tool/skill needs a Playwright implementation.

// replay/registry.ts

import { loginSkill } from "./skills/login";

import { searchProductSkill } from "./skills/search";

import { createOrderSkill } from "./skills/order";

export const skillRegistry = {

  login: loginSkill,

  search_product: searchProductSkill,

  create_order: createOrderSkill

};

Step 3: Implement Each Skill

Example:

// replay/skills/search.ts

export async function searchProductSkill(

  page,

  args

) {

  await page.fill(

    "#keyword",

    args.keyword

  );

  await [page.click](http://page.click)("#search");

  await page.waitForLoadState(

    "networkidle"

  );

}

Step 4: Build the Replay Runner

import fs from "fs";

import { skillRegistry } from "./registry";

export async function replayTrace(

  page,

  traceFile

) {

  const trace = JSON.parse(

    fs.readFileSync(traceFile, "utf8")

  );

  for (const step of trace.steps) {

    const skill =

      skillRegistry\[step.tool\];

    await skill(

      page,

      step.args

    );

  }

}

Step 5: Execute with Playwright

import { test } from "@playwright/test";

import { replayTrace } from "../replay";

test(

  "Replay Agent Trace",

  async ({ page }) =&gt; {

    await page.goto(

      "[http://localhost:3000](http://localhost:3000)"

    );

    await replayTrace(

      page,

      "traces/trace-001.json"

    );

  }

);

Run:

npx playwright test

Step 6: Turn It Into a Skill

If you're using Semantic Kernel:

class ReplaySkill:

    @kernel\_function

    async def replay(

        self,

        trace\_id: str

    ):

        [subprocess.run](http://subprocess.run)(\[

            "npx",

            "playwright",

            "test",

            f"--grep={trace\_id}"

        \])

Now the agent can invoke:

Replay trace-001

and automatically run Playwright.

Step 7: Add Screenshots

After every step:

await page.screenshot({

  path: `output/${step.tool}.png`

});

Output:

output/

login.png

search_product.png

create_order.png

This is extremely useful for debugging AI agents.

Step 8: Add Assertions

Without assertions, replay only tells you that clicks happened.

Verify the result:

await expect(

    page.locator(".product")

).toContainText("iPhone");

or:

await expect(

    page.locator(".success")

).toBeVisible();

Step 9: Integrate into CI/CD

For your architecture:

Next.js

Python API

PostgreSQL

AWS

Terraform

Add to GitHub Actions:

- name: Run Agent Replay Tests

  run: |

    npm ci

    npx playwright install

    npx playwright test

Every PR will verify that:

prompts still work

tool calls still work

UI flow still works

results are still correct

Even Better: Auto-Generate Traces

You can build a generic helper:

@trace_tool

async def search_product(keyword):

    ...

which automatically records:

{

  "tool": "search_product",

  "args": {

    "keyword": "iphone"

  }

}

into a trace file.

Then your workflow becomes:

Production Agent

      ↓

Auto Trace

      ↓

trace.json

      ↓

ReplaySkill

      ↓

Playwright

      ↓

Validation

This is actually very close to how professional AI-agent testing platforms work. They capture tool executions, store them as structured traces, replay them deterministically, and compare the results across model, prompt, and code changes.

For your Next.js + Python Agent + AWS project, I'd implement it as a standalone package:

packages/

agent-tracer/

agent-replay/

agent-validator/

so every agent in your system can record and replay executions with exactly the same framework.