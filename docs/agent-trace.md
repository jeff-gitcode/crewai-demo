If you want to explain it in English, here is a polished version:

How to Use Playwright to Reproduce a Skill Execution Flow in an AI Agent

When discussing AI Agents, a Skill (or Tool) is typically an executable capability invoked by the agent, such as:

Logging into a website

Searching for information

Creating an order

Calling an API

Querying a database

Playwright cannot directly reproduce the agent's internal reasoning process, but it can reproduce and validate the actions performed by the Skill.

There are several approaches depending on your testing goals.

1. Record Browser Actions

If the Skill interacts with a web application, you can use Playwright's code generation feature:

npx playwright codegen [https://example.com](https://example.com)

Playwright records your actions and generates a test:

import { test, expect } from '@playwright/test';

test('login skill', async ({ page }) =&gt; {

  await page.goto('[https://example.com](https://example.com)');

  await page.fill('#username', 'admin');

  await page.fill('#password', 'password');

  await [page.click](http://page.click)('button[type="submit"]');

  await expect(page.locator('h1')).toContainText('Dashboard');

});

This reproduces the Skill's external behavior rather than the agent's decision-making process.

2. Capture and Replay API Calls

Many Skills ultimately invoke backend APIs.

For example:

Agent

 └── SearchProductSkill

      └── POST /api/products/search

You can intercept requests and responses in Playwright:

page.on('request', request =&gt; {

  console.log(request.url());

  console.log(request.postData());

});

page.on('response', async response =&gt; {

  console.log(response.url());

  console.log(await response.text());

});

Once you identify the API contract, you can mock it:

await page.route(

  '**/api/products/search',

  route =&gt; route.fulfill({

    status: 200,

    body: JSON.stringify({

      items: \[\]

    })

  })

);

This allows isolated testing of the Skill without depending on the real backend.

3. Record Agent Traces

This is usually the most valuable approach.

Many Agent frameworks support tracing.

OpenAI Agents SDK

with trace("shopping_agent"):

    result = [agent.run](http://agent.run)(...)

Example output:

{

  "tool_calls": [

    {

      "name": "search\_product",

      "arguments": {

        "keyword": "iphone"

      }

    }

  ]

}

Semantic Kernel

logging.basicConfig(level=logging.DEBUG)

Example log:

Tool Call:

search_product("iphone")

You can then convert these traces into deterministic Playwright tests.

4. Build a Replay Framework (Recommended)

Suppose your agent trace looks like:

[

  {

    "tool": "login"

  },

  {

    "tool": "search\_product",

    "args": {

      "keyword": "iphone"

    }

  },

  {

    "tool": "create\_order"

  }

]

Create Playwright implementations for each Skill:

const skills = {

  login: async (page) =&gt; {

    // login logic

  },

  search_product: async (page, args) =&gt; {

    // search logic

  },

  create_order: async (page) =&gt; {

    // order creation logic

  }

};

Replay the trace:

for (const step of trace) {

  await skillspage, step.args;

}

This creates a reusable replay engine:

Agent Trace

      ↓

JSON

      ↓

Playwright Replay

      ↓

Automated Validation

AI Agent Testing Architecture

For a system like:

Frontend (Next.js)

        ↓

Python Agent API

        ↓

Agent

        ↓

Skills / Tools

        ↓

AWS / PostgreSQL / External APIs

A good testing architecture is:

1. Capture Agent Trace

        ↓

2. Save Trace as JSON

        ↓

3. Replay via Playwright

        ↓

4. Validate Outputs

        ↓

5. Run in CI/CD

Recommended project structure:

tests/

├── traces/

│   ├── search.json

│   ├── order.json

│

├── replay/

│   ├── skill-runner.ts

│

├── specs/

│   ├── order.spec.ts

│

└── snapshots/

Benefits:

Detect prompt regressions

Detect tool-call changes

Validate Skill parameters

Verify UI behavior

Compare outputs across releases

Integrate with CI/CD pipelines

In practice, the most effective strategy is:

Capture Agent Execution Trace → Convert to Structured JSON → Replay with Playwright → Assert Expected Results

This approach is widely used for testing Agent-based applications built with Semantic Kernel, LangGraph, OpenAI Agents SDK, Copilot Studio Agents, and custom AI Agent frameworks.