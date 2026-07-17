/**
 * Table — Reusable table matching Figma dashboard design.
 */
export default function Table({ columns, data, renderRow, emptyMessage = 'Sin resultados' }) {
  return (
    <div className="w-full overflow-x-auto bg-white border border-slate-200 rounded-2xl shadow-card">
      <table className="w-full text-left">
        <thead>
          <tr className="bg-slate-50 border-b border-slate-200">
            {columns.map((col, i) => (
              <th
                key={i}
                className={`px-4 py-3.5 text-xs font-bold text-slate-500 uppercase tracking-wide ${col.className || ''}`}
                style={{ width: col.width }}
              >
                {col.label}
              </th>
            ))}
          </tr>
        </thead>
        <tbody className="divide-y divide-slate-100">
          {data.length === 0 ? (
            <tr>
              <td
                colSpan={columns.length}
                className="px-4 py-12 text-center text-sm text-slate-400"
              >
                {emptyMessage}
              </td>
            </tr>
          ) : (
            data.map((row, i) => renderRow(row, i))
          )}
        </tbody>
      </table>
    </div>
  );
}
