# Bolt prompt: CodeCraftHub dashboard

Paste the prompt below into Bolt.new or Bolt.diy. Before you generate, check that `API_BASE_URL` matches where your backend runs.

---

Create a single-file web dashboard called **CodeCraftHub** as ONE `index.html` file with inline CSS and vanilla JavaScript. No frameworks, no build step, and no external libraries or CDNs.

**Backend API** (already built and running; do NOT create a backend or mock data):
- Base URL: `const API_BASE_URL = 'http://localhost:5000/api/courses';` declared at the top of the script so it is easy to change.
- `GET    {API_BASE_URL}` returns `{ success, count, data: Course[] }`. Optional query params: `?search=text` and `?status=In Progress`.
- `GET    {API_BASE_URL}/stats` returns `{ success, data: { total, byStatus: { "Not Started", "In Progress", "Completed" } } }`.
- `GET    {API_BASE_URL}/:id` returns `{ success, data: Course }`.
- `POST   {API_BASE_URL}` with a JSON body `{ name, description, target_date, status }` returns 201 `{ success, message, data: Course }`.
- `PUT    {API_BASE_URL}/:id` with a JSON body of any subset of those fields returns 200 `{ success, message, data: Course }`.
- `DELETE {API_BASE_URL}/:id` returns 200 `{ success, message, data: Course }`.
- Errors return 400/404/500 as `{ success: false, error: "message", details?: ["..."] }`.
- Course: `{ id: number, name: string (max 100), description: string (max 500), target_date: "YYYY-MM-DD", status: "Not Started" | "In Progress" | "Completed", created_at, updated_at? }`.
- Send `Content-Type: application/json` on POST and PUT.

**Layout:**
1. A header bar with the title "CodeCraftHub" and the subtitle "Personalized learning dashboard: manage your courses".
2. A row of 4 stat cards (Total, Not Started, In Progress, Completed), loaded from `/stats` and refreshed after every create, update and delete.
3. A form card with Course name (text, required, maxlength 100), Target date (date input, required), Description (textarea, required, maxlength 500) and Status (select with exactly the 3 values). The submit button reads "Add course". In edit mode the form title becomes "Edit course: {name}", the button becomes "Save changes", and a "Cancel edit" button appears that resets the form.
4. A courses card with a search box (debounced 300 ms, uses `?search=`), a status filter dropdown (uses `?status=`), and a table with the columns Name, Description, Target date, Status (a coloured pill: grey for Not Started, amber for In Progress, green for Completed) and Actions (Edit and Delete buttons).

**Behaviour:**
- Load courses and stats on page load.
- Validate the form on the client before sending (all fields required) and show the errors inline under the form.
- Edit fills the form with the course's values and scrolls to it. Saving sends a PUT.
- Delete asks for confirmation with `confirm()` naming the course, then sends a DELETE.
- Show a toast in the bottom-right corner for success (green) and errors (red) that disappears after 3 seconds.
- Show API error messages to the user, including each item of `details`. If fetch fails at network level, show "Cannot reach the API at {API_BASE_URL}. Is the backend running?".
- Show a loading row while fetching, and an empty-state row ("No courses found. Add your first course above.") when the list is empty.
- Disable a button while its request is in flight.
- **Security:** escape every value from the API (`& < > " '`) before inserting it into HTML. Use event delegation on the table body for the Edit and Delete buttons, with no inline `onclick` that contains data.

**Style:** clean, modern and responsive. A light grey background, white cards with a 10px radius and a subtle border, and indigo (#4f46e5) as the primary colour with a red danger button. A system font stack. On screens under 720px, show the stats as 2 columns and the form as 1 column, and hide the description column. Labels on every input, and visible focus outlines.
