import { test } from '@e2e-dev/web';
import { expect, unique } from 'e2e';

type Todo = { id: number; title: string; completed: boolean };

const body = (title: string, completed = false) => JSON.stringify({ title, completed });

test.describe('todo journey in Swagger UI', { tags: ['journey'] }, () => {
  test('todo CRUD journey in Swagger UI', async ({ app, browser, request }) => {
    let createdId = 0;
    let created: Todo | undefined;
    let createdStatus = 0;
    let listed: Todo[] = [];
    let listStatus = 0;
    let read: Todo | undefined;
    let readStatus = 0;
    let updated: Todo | undefined;
    let updateStatus = 0;
    let deleteStatus = 0;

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
      createdStatus = response.status;
      created = await response.json<Todo>();
      createdId = created.id;
    });

    const list = browser.locator('.opblock-get').filter({ hasText: '/todos' }).first();
    await test.step('List todos', async () => {
      await list.getByRole('button', 'GET /todos List Todos').tap();
      await list.getByRole('button', 'Try it out').tap();
      const [response] = await Promise.all([
        browser.waitForResponse({ method: 'GET', url: '**/todos' }),
        list.getByRole('button', 'Execute').tap(),
      ]);
      listStatus = response.status;
      listed = await response.json<Todo[]>();
    });

    const getItem = browser.locator('.opblock-get').filter({ hasText: '/todos/{todo_id}' }).first();
    await test.step('Read the created todo', async () => {
      await getItem.getByRole('button', 'GET /todos/{todo_id} Get Todo').tap();
      await getItem.getByRole('button', 'Try it out').tap();
      await getItem.getByRole('textbox', 'todo_id').fill(String(createdId));
      const [response] = await Promise.all([
        browser.waitForResponse({ method: 'GET', url: `**/todos/${createdId}` }),
        getItem.getByRole('button', 'Execute').tap(),
      ]);
      readStatus = response.status;
      read = await response.json<Todo>();
    });

    const put = browser.locator('.opblock-put').first();
    await test.step('Update the todo', async () => {
      await put.getByRole('button', 'PUT /todos/{todo_id} Update Todo').tap();
      await put.getByRole('button', 'Try it out').tap();
      await put.getByRole('textbox', 'todo_id').fill(String(createdId));
      await browser.locator('.opblock-put >> nth=0 >> textarea').fill(body('journey todo updated', true));
      const [response] = await Promise.all([
        browser.waitForResponse({ method: 'PUT', url: `**/todos/${createdId}` }),
        put.getByRole('button', 'Execute').tap(),
      ]);
      updateStatus = response.status;
      updated = await response.json<Todo>();
    });

    const del = browser.locator('.opblock-delete').first();
    await test.step('Delete the todo', async () => {
      await del.getByRole('button', 'DELETE /todos/{todo_id} Delete Todo').tap();
      await del.getByRole('button', 'Try it out').tap();
      await del.getByRole('textbox', 'todo_id').fill(String(createdId));
      const [response] = await Promise.all([
        browser.waitForResponse({ method: 'DELETE', url: `**/todos/${createdId}` }),
        del.getByRole('button', 'Execute').tap(),
      ]);
      deleteStatus = response.status;
    });

    // Every assertion is at the end; the steps above are the recorded beats.
    const finalList = await request.get('/todos');
    const remaining = await finalList.json<Todo[]>();
    const liveTable = (operation: 'post' | 'get' | 'put' | 'delete', index = 0) =>
      browser.locator(`.opblock-${operation} >> nth=${index} >> .live-responses-table`);

    await expect(browser.locator('.swagger-ui')).toBeVisible();
    await expect(liveTable('post')).toContainText('201');
    await expect(liveTable('post')).toContainText('journey todo');
    await expect(liveTable('get', 0)).toContainText('200');
    await expect(liveTable('get', 0)).toContainText('journey todo');
    await expect(liveTable('get', 1)).toContainText('200');
    await expect(liveTable('get', 1)).toContainText('journey todo');
    await expect(liveTable('put')).toContainText('200');
    await expect(liveTable('put')).toContainText('journey todo updated');
    await expect(liveTable('delete')).toContainText('204');

    expect(createdStatus).toBe(201);
    expect(created).toMatchObject({ id: createdId, title: 'journey todo', completed: false });
    expect(listStatus).toBe(200);
    expect(listed.some((todo) => todo.id === createdId)).toBe(true);
    expect(readStatus).toBe(200);
    expect(read).toEqual(created);
    expect(updateStatus).toBe(200);
    expect(updated).toMatchObject({ id: createdId, title: 'journey todo updated', completed: true });
    expect(deleteStatus).toBe(204);
    expect(remaining.some((todo) => todo.id === createdId)).toBe(false);
    expect(remaining.some((todo) => todo.title === 'journey todo updated')).toBe(false);
  });

  test('reads a missing todo as 404 in Swagger UI', async ({ app, browser, request }) => {
    const missingId = 999999;
    let status = 0;
    let detail = '';
    const getItem = browser.locator('.opblock-get').filter({ hasText: '/todos/{todo_id}' }).first();

    await test.step('Ask for a todo that does not exist', async () => {
      await app.open('/docs');
      await getItem.getByRole('button', 'GET /todos/{todo_id} Get Todo').tap();
      await getItem.getByRole('button', 'Try it out').tap();
      await getItem.getByRole('textbox', 'todo_id').fill(String(missingId));
      const [response] = await Promise.all([
        browser.waitForResponse({ method: 'GET', url: `**/todos/${missingId}` }),
        getItem.getByRole('button', 'Execute').tap(),
      ]);
      status = response.status;
      detail = (await response.json<{ detail: string }>()).detail;
    });

    const apiResponse = await request.get(`/todos/${missingId}`);
    const apiBody = await apiResponse.json<{ detail: string }>();

    await expect(getItem.getByRole('row').filter({ hasText: 'Todo not found' })).toContainText('404');
    expect(status).toBe(404);
    expect(detail).toBe('Todo not found');
    expect(apiResponse.status).toBe(404);
    expect(apiBody).toEqual({ detail: 'Todo not found' });
  });

  test('rejects an invalid todo body without creating it', async ({ app, browser, request }) => {
    const invalidTitle = `${unique('invalid todo').value} ${'x'.repeat(201)}`.slice(0, 201);
    let status = 0;
    let responseBody = '';
    const post = browser.locator('.opblock-post').first();

    await test.step('Submit a title longer than 200 characters', async () => {
      await app.open('/docs');
      await post.getByRole('button', 'POST /todos Create Todo').tap();
      await post.getByRole('button', 'Try it out').tap();
      await post.getByRole('textbox').fill(body(invalidTitle));
      const [response] = await Promise.all([
        browser.waitForResponse({ method: 'POST', url: '**/todos' }),
        post.getByRole('button', 'Execute').tap(),
      ]);
      status = response.status;
      responseBody = await response.text();
    });

    const listed = await request.get('/todos');
    const items = await listed.json<Todo[]>();

    await expect(
      post.getByRole('row').filter({ hasText: 'String should have at most 200 characters' }),
    ).toContainText('422');
    expect(status).toBe(422);
    expect(responseBody).toContain('String should have at most 200 characters');
    expect(listed.status).toBe(200);
    expect(items.some((todo) => todo.title === invalidTitle)).toBe(false);
  });
});
