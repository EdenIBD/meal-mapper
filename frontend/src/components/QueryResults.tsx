import { Braces, Check, FileKey2, ShieldCheck, TriangleAlert } from "lucide-react";
import { queryGeneratorUnavailable } from "../queryState";
import type { QueryResponse } from "../types";

function QueryCell({ value }: { value: unknown }) {
  let text: string;
  if (value == null) text = "—";
  else if (Array.isArray(value)) text = value.map(String).join(", ");
  else if (typeof value === "object") text = JSON.stringify(value);
  else text = String(value);
  return <>{text}</>;
}

export function QueryResults({ query }: { query?: QueryResponse }) {
  const columns = query?.rows[0] ? Object.keys(query.rows[0]) : [];
  const emptyDescription = "Natural language → Cypher → Neo4j";
  return (
    <section className="query-results-panel" aria-labelledby="query-results-title">
      <div className="panel-title-row">
        <div>
          <p id="query-results-title">Query results</p>
          <span>{query && !query.error ? `${query.rows.length} rows returned by Neo4j` : emptyDescription}</span>
        </div>
        <Braces aria-hidden />
      </div>
      {!query || query.error || query.rows.length === 0 ? (
        <div className="query-results-empty">
          {query?.error ? <TriangleAlert aria-hidden /> : <FileKey2 aria-hidden />}
          <h2>{query?.error ? "Candidate withheld before execution." : query ? "No rows matched this question." : "Ask a structured FoodGraph question."}</h2>
          <p>{query?.error ? query.rejection_reason || query.error : query ? "The validated query completed successfully and returned zero rows." : "Enter a question above. The generated Cypher, execution decision and returned rows will appear here."}</p>
        </div>
      ) : (
        <div className="query-table-wrap">
          <table>
            <caption>{query.rows.length} rows returned by the validated query</caption>
            <thead>
              <tr>{columns.map((column) => <th scope="col" key={column}>{column.replaceAll("_", " ")}</th>)}</tr>
            </thead>
            <tbody>
              {query.rows.map((row, rowIndex) => (
                <tr key={`${rowIndex}-${JSON.stringify(row)}`}>
                  {columns.map((column) => (
                    <td key={column} data-label={column.replaceAll("_", " ")}>
                      <QueryCell value={row[column]} />
                    </td>
                  ))}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </section>
  );
}

export function QuerySafetyLedger({ query }: { query?: QueryResponse }) {
  const generatorUnavailable = queryGeneratorUnavailable(query);
  const candidateRejected = Boolean(!generatorUnavailable && (query?.fallback_used || query?.error));
  return (
    <aside className="evidence-ledger query-ledger" aria-labelledby="query-ledger-title">
      <div className="panel-title-row ledger-title">
        <div>
          <p id="query-ledger-title">Query ledger</p>
          <span>Generation is not execution</span>
        </div>
        <ShieldCheck aria-hidden />
      </div>
      {!query ? (
        <div className="ledger-empty">
          <FileKey2 aria-hidden />
          <strong>No query has been executed.</strong>
          <p>The generated candidate must pass validation and Neo4j EXPLAIN first.</p>
        </div>
      ) : (
        <div className="ledger-content">
          <section className={candidateRejected || generatorUnavailable ? "ledger-query-rejected" : "ledger-query-passed"}>
            <span className="ledger-index">1</span>
            <p>Model candidate</p>
            <h2>{generatorUnavailable ? "Unavailable" : candidateRejected ? "Rejected" : "Accepted"}</h2>
            <div className="ledger-callout">
              {generatorUnavailable || candidateRejected ? <TriangleAlert aria-hidden /> : <Check aria-hidden />}
              <span>{generatorUnavailable ? query.fallback_reason || query.rejection_reason || "No model candidate was produced" : candidateRejected ? query.rejection_reason || query.fallback_reason || "Failed a safety gate" : "Passed validation and is executable"}</span>
            </div>
          </section>
          <section className="ledger-query-passed">
            <span className="ledger-index">2</span>
            <p>Execution gate</p>
            <h3>{query.explain?.ok ? "EXPLAIN passed" : "Withheld"}</h3>
            <dl>
              <div><dt>Query used</dt><dd>{query.error ? "Nothing executed" : query.fallback_used ? "Reviewed fallback" : "Validated candidate"}</dd></div>
              <div><dt>Database</dt><dd>Protected from generated writes</dd></div>
            </dl>
          </section>
          <section className="ledger-query-passed">
            <span className="ledger-index">3</span>
            <p>Result</p>
            <h3>{query.rows.length} rows</h3>
            <dl><div><dt>Scope</dt><dd>User-requested graph query</dd></div></dl>
          </section>
        </div>
      )}
      <div className="ledger-boundary">
        This scene proves query safety and returned rows; it does not attach source/time evidence to every aggregate row.
      </div>
    </aside>
  );
}
