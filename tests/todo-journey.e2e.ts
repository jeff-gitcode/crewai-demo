import { test } from '@e2e-dev/web';
import { expect } from 'e2e';

const body = (title: string, completed = false) => JSON.stringify({ title, completed });

test('todo CRUD journey in Swagger UI', { tags: ['journey'] }, async ({ app, browser, request }) => {
  let createdId = 0;

  await test.step('Open the API documentation', async () => {
    await app.open('/docs');
  });

  const post = browser.locator('.opblock-post').first();
  await test.step('Create a todo', async () => {
    await post.getByRole('button', 'POST /todos Create Todo').tap();
    await post.getByRole('button', 'Try it out').tap();
    await post.getByRole('textbox').fill(body('journey todo'));
    const [response] = await Promise.all([
      browser.waitForResponse({ method: 'POST', url: '**/todos' }),
      post.getByRole('button', 'Execute').tap(),
    ]);
    createdId = (await response.json<{ id: number }>()).id;
  });

  const list = browser.locator('.opblock-get').filter({ hasText: '/todos' }).first();
  await test.step('List todos', async () => {
    await list.getByRole('button', 'GET /todos List Todos').tap();
    await list.getByRole('button', 'Try it out').tap();
    await list.getByRole('button', 'Execute').tap();
  });

  const getItem = browser.locator('.opblock-get').filter({ hasText: '/todos/{todo_id}' }).first();
  await test.step('Read the created todo', async () => {
    await getItem.getByRole('button', 'GET /todos/{todo_id} Get Todo').tap();
    await getItem.getByRole('button', 'Try it out').tap();
    await getItem.getByRole('textbox', 'todo_id').fill(String(createdId));
    await getItem.getByRole('button', 'Execute').tap();
  });

  const put = browser.locator('.opblock-put').first();
  await test.step('Update the todo', async () => {
    await put.getByRole('button', 'PUT /todos/{todo_id} Update Todo').tap();
    await put.getByRole('button', 'Try it out').tap();
    await put.getByRole('textbox', 'todo_id').fill(String(createdId));
    await browser.locator('.opblock-put >> nth=0 >> textarea').fill(body('journey todo updated', true));
    await put.getByRole('button', 'Execute').tap();
  });

  const del = browser.locator('.opblock-delete').first();
  await test.step('Delete the todo', async () => {
    await del.getByRole('button', 'DELETE /todos/{todo_id} Delete Todo').tap();
    await del.getByRole('button', 'Try it out').tap();
    await del.getByRole('textbox', 'todo_id').fill(String(createdId));
    await del.getByRole('button', 'Execute').tap();
  });

  // Every assertion is at the end; the steps above are the recorded beats.
  const finalList = await request.get('/todos');
  const remaining = await finalList.json<{ id: number; title: string }[]>();

  await expect(browser.locator('.swagger-ui')).toBeVisible();
  await expect(browser.locator('.opblock-post >> nth=0 >> .live-responses-table .response-col_status').filter({ hasText: '201' })).toContainText('201');
  expect(remaining.some((todo) => todo.title === 'journey todo updated')).toBe(false);
  expect(remaining.some((todo) => todo.id === createdId)).toBe(false);
});
