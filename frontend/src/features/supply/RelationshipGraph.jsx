const KIND_COLOR = { listed_company: "var(--mq-accent, #3b82f6)", private_company: "#8b5cf6", industry: "#f59e0b", commodity: "#ef4444", region: "#10b981", infrastructure: "#6b7280", product: "#ec4899" };
const STATUS_DASH = { documented: "", hypothesis: "2 3", unverified: "5 4", historical: "1 4", contradicted: "8 3 1 3" };

export function RelationshipGraph({ graph, onSelectNode, onSelectEdge }) {
  const W = 640, H = 380, cx = W / 2, cy = H / 2;
  const levels = [0, 1, 2].map((l) => graph.nodes.filter((n) => n.level === l));
  const pos = {};
  levels.forEach((ns, l) => ns.forEach((n, i) => {
    const r = l === 0 ? 0 : l === 1 ? 120 : 175;
    const a = (2 * Math.PI * i) / Math.max(ns.length, 1) + (l === 2 ? 0.3 : 0);
    pos[n.id] = [cx + r * Math.cos(a), cy + r * Math.sin(a)];
  }));
  return (
    <div data-testid="supply-graph">
      <svg viewBox={`0 0 ${W} ${H}`} className="w-full rounded border border-mq-line bg-mq-input" role="img" aria-label="Relationship graph">
        <defs><marker id="arrow" viewBox="0 0 10 10" refX="16" refY="5" markerWidth="6" markerHeight="6" orient="auto-start-reverse"><path d="M0,0 L10,5 L0,10 z" fill="currentColor" /></marker></defs>
        {graph.edges.map((e) => pos[e.source] && pos[e.target] && (
          <line key={e.id} x1={pos[e.source][0]} y1={pos[e.source][1]} x2={pos[e.target][0]} y2={pos[e.target][1]} stroke="currentColor"
            className={`cursor-pointer ${e.indirect ? "text-mq-muted/40" : "text-mq-muted"}`} strokeWidth={e.status === "documented" ? 2 : 1.2} strokeDasharray={STATUS_DASH[e.status]}
            markerEnd="url(#arrow)" onClick={() => onSelectEdge(e.id)} data-testid={`graph-edge-${e.id}`}><title>{`${e.type.replaceAll("_", " ")} · ${e.status} · ${e.sources} source(s)${e.indirect ? " · indirect (context only)" : ""}`}</title></line>))}
        {graph.nodes.map((n) => (
          <g key={n.id} transform={`translate(${pos[n.id][0]},${pos[n.id][1]})`} className="cursor-pointer" onClick={() => onSelectNode(n.id)} data-testid={`graph-node-${n.id}`}>
            <circle r={n.level === 0 ? 11 : 8} fill={KIND_COLOR[n.kind]} opacity={n.level === 2 ? 0.55 : 1} />
            <text y={n.level === 0 ? 24 : 20} textAnchor="middle" className="fill-current text-[10px]">{n.name.slice(0, 22)}</text>
          </g>))}
      </svg>
      <p className="mt-1 text-[10px] text-mq-muted">Arrows point source → target. Solid = documented; dashed = hypothesis / unverified / historical / contradicted. Colours = entity type. {graph.note} {graph.truncated ? `Limited to ${graph.max_nodes} nodes.` : ""}</p>
    </div>
  );
}
