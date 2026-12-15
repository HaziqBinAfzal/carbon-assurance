export default function ReadableEvidence({value}: {
  value: unknown
}) {
  if(value === null || value === undefined)
    return <span>Not available</span>

  if(typeof value === 'boolean')
    return <span>{value?'Yes':'No'}</span>

  if(typeof value !== 'object')
    return <span>{String(value)}</span>

  return <table className="evidence-table">
    <tbody>
      {Object.entries(value).map(([key,item])=>
        <tr key={key}>
          <th>{key.replaceAll('_',' ')}</th>
          <td><ReadableEvidence value={item}/></td>
        </tr>
      )}
    </tbody>
  </table>
}
