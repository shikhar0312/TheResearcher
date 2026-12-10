import React from "react";

export default function Report({ report }) {
  const sources = Object.entries(report.sources);
  const numbers = new Map(sources.map(([id], i) => [id, i + 1]));
  return <article>
    <h2>Research report</h2>
    {!report.paragraphs.length && <p>The available sources did not support any findings.</p>}
    {report.paragraphs.map((paragraph, i) => <p key={i}>
      {paragraph.map(claim => <React.Fragment key={claim.source_id + claim.text}>
        {claim.text} <a href={`#source-${claim.source_id}`} aria-label={`Source ${numbers.get(claim.source_id)}`}>[{numbers.get(claim.source_id)}]</a>{" "}
      </React.Fragment>)}
    </p>)}
    {sources.length > 0 && <>
      <h3>Source passages</h3>
      <ol>{sources.map(([id, source]) => <li key={id} id={`source-${id}`}>
        <strong>{source.url ? <a href={source.url}>{source.title}</a> : source.title}</strong>
        <blockquote>{source.excerpt}</blockquote>
      </li>)}</ol>
    </>}
  </article>;
}
