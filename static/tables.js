// Filter locally: no new database requests while typing.
document.querySelectorAll('[data-filter]').forEach(input => {
  const table = document.getElementById(input.dataset.filter);
  input.addEventListener('input', () => {
    const query = input.value.toLowerCase().trim();
    for (const row of table.tBodies[0].rows) {
      row.hidden = !row.textContent.toLowerCase().includes(query);
    }
  });
});
// Sort the existing table rows; numeric values use numeric ordering.
document.querySelectorAll('[data-sortable]').forEach(table => {
  const headers = [...table.tHead.rows[0].cells];
  headers.slice(0, -1).forEach((th, index) => {
    const button = document.createElement('button');
    const label = th.textContent;
    button.type = 'button'; button.className = 'sort-button'; button.textContent = label + ' ↕';
    th.replaceChildren(button);
    button.addEventListener('click', () => {
      const ascending = th.getAttribute('aria-sort') !== 'ascending';
      headers.forEach(h => { h.removeAttribute('aria-sort'); const b=h.querySelector('button'); if(b) b.textContent=b.textContent.replace(/ [↕↑↓]$/, ' ↕'); });
      th.setAttribute('aria-sort', ascending ? 'ascending' : 'descending');
      button.textContent = label + (ascending ? ' ↑' : ' ↓');
      const body = table.tBodies[0];
      const rows = [...body.rows];
      if (rows.some(row => row.cells.length <= index)) return;
      rows.sort((a,b) => (ascending ? 1 : -1) * a.cells[index].textContent.trim().localeCompare(b.cells[index].textContent.trim(), undefined, {numeric:true}));
      rows.forEach(row => body.appendChild(row));
    });
  });
});
