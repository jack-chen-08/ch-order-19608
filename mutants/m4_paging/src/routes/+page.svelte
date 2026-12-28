<script>
  let { data } = $props();
</script>

<main>
  <h1>Courtside 场地预约台</h1>
  <p class="sub">场地筛选与当日预约一览（营业时段 {data.openHour}–{data.closeHour}，最小粒度 {data.slotMinutes} 分钟）</p>

  <form method="GET" class="filter">
    <label>
      场地
      <select name="venue" data-testid="venue-filter">
        <option value="">全部场地</option>
        {#each data.venues as v}
          <option value={v.id} selected={v.id === data.venue}>{v.name}</option>
        {/each}
      </select>
    </label>
    <label>
      日期
      <input type="date" name="date" value={data.date} data-testid="date-filter" />
    </label>
    <button type="submit">查询</button>
  </form>

  {#if data.error}
    <p class="error" data-testid="error-banner">{data.error}</p>
  {/if}

  <p class="count" data-testid="row-count">共 {data.total} 条预约</p>

  <table>
    <thead>
      <tr>
        <th>编号</th>
        <th>场地</th>
        <th>日期</th>
        <th>时段</th>
        <th>预约人</th>
        <th>状态</th>
      </tr>
    </thead>
    <tbody>
      {#each data.rows as row (row.id)}
        <tr data-testid="booking-row" data-id={row.id}>
          <td>{row.id}</td>
          <td>{data.venueName[row.venueId] || row.venueId}</td>
          <td>{row.date}</td>
          <td>{row.start}–{row.end}</td>
          <td>{row.user}</td>
          <td>{row.status}</td>
        </tr>
      {/each}
    </tbody>
  </table>
</main>

<style>
  main { font-family: system-ui, sans-serif; margin: 1.5rem; }
  .filter { display: flex; gap: 0.75rem; align-items: end; margin-bottom: 1rem; }
  .error { color: #b00020; font-weight: 600; }
  table { border-collapse: collapse; }
  th, td { border: 1px solid #ccc; padding: 0.3rem 0.6rem; text-align: left; }
</style>
