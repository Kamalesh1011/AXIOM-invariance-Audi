import { useEffect, useRef } from 'react'
import * as d3 from 'd3'

const RISK_COLORS = {
  CRITICAL: '#dc2626',
  HIGH: '#f97316',
  MEDIUM: '#facc15',
  LOW: '#4ade80',
}

const ROLE_COLORS = {
  target: '#ef4444',
  parent: '#22c55e',
  other: '#6b7280',
}

/**
 * D3 force-directed DAG canvas.
 *
 * Props:
 *  - nodes: [{ id, label }]
 *  - edges: [{ source, target }]
 *  - targetId: optional, the target node id (colored red)
 *  - parentIds: optional set/array of direct causal parent ids (colored green)
 *  - auditScores: optional { feature: { risk_label, spurious_risk_score } }
 *      When present, nodes are colored by risk instead of role.
 *  - onAddEdge: (fromId, toId) => void  (optional)
 *  - onDeleteNode: (id) => void         (optional)
 *  - editable: bool (default false)
 */
export default function DAGGraph({
  nodes = [],
  edges = [],
  targetId,
  parentIds = [],
  auditScores = null,
  onAddEdge,
  onDeleteNode,
  editable = false,
}) {
  const svgRef = useRef(null)
  const stateRef = useRef({ sim: null, linkSel: null, nodeSel: null, labelSel: null })

  useEffect(() => {
    const svg = d3.select(svgRef.current)
    svg.selectAll('*').remove()

    const width = svgRef.current.clientWidth || 640
    const height = svgRef.current.clientHeight || 420

    // Arrowhead marker.
    svg
      .append('defs')
      .append('marker')
      .attr('id', 'arrow')
      .attr('viewBox', '0 -5 10 10')
      .attr('refX', 22)
      .attr('refY', 0)
      .attr('markerWidth', 7)
      .attr('markerHeight', 7)
      .attr('orient', 'auto')
      .append('path')
      .attr('d', 'M0,-5L10,0L0,5')
      .attr('fill', '#94a3b8')

    const parentSet = new Set(parentIds)

    const simNodes = nodes.map((n) => ({
      ...n,
      id: String(n.id),
      x: width / 2 + (Math.random() - 0.5) * 200,
      y: height / 2 + (Math.random() - 0.5) * 200,
    }))
    const simLinks = edges.map((e) => ({
      source: String(e.source),
      target: String(e.target),
    }))

    const colorFor = (n) => {
      if (auditScores && auditScores[n.id]) {
        return RISK_COLORS[auditScores[n.id].risk_label] || ROLE_COLORS.other
      }
      if (String(n.id) === String(targetId)) return ROLE_COLORS.target
      if (parentSet.has(String(n.id))) return ROLE_COLORS.parent
      return ROLE_COLORS.other
    }

    const link = svg
      .append('g')
      .attr('stroke', '#475569')
      .attr('stroke-width', 1.6)
      .selectAll('line')
      .data(simLinks)
      .join('line')
      .attr('marker-end', 'url(#arrow)')

    const node = svg
      .append('g')
      .selectAll('circle')
      .data(simNodes)
      .join('circle')
      .attr('r', (n) => (String(n.id) === String(targetId) ? 14 : 10))
      .attr('fill', colorFor)
      .attr('stroke', '#0b1020')
      .attr('stroke-width', 2)
      .style('cursor', editable ? 'pointer' : 'grab')

    const label = svg
      .append('g')
      .selectAll('text')
      .data(simNodes)
      .join('text')
      .attr('class', 'dag-node-label')
      .attr('dy', -16)
      .attr('text-anchor', 'middle')
      .text((d) => d.label || d.id)

    const simulation = d3
      .forceSimulation(simNodes)
      .force(
        'link',
        d3
          .forceLink(simLinks)
          .id((d) => d.id)
          .distance(110)
          .strength(0.6),
      )
      .force('charge', d3.forceManyBody().strength(-420))
      .force('center', d3.forceCenter(width / 2, height / 2))
      .force('collide', d3.forceCollide().radius(34))

    stateRef.current = { sim: simulation, linkSel: link, nodeSel: node, labelSel: label }

    // Drag.
    const drag = d3
      .drag()
      .on('start', (event, d) => {
        if (!event.active) simulation.alphaTarget(0.3).restart()
        d.fx = d.x
        d.fy = d.y
      })
      .on('drag', (event, d) => {
        d.fx = event.x
        d.fy = event.y
      })
      .on('end', (event, d) => {
        if (!event.active) simulation.alphaTarget(0)
        d.fx = null
        d.fy = null
      })
    node.call(drag)

    // Click: highlight parents/children; in editable mode support delete.
    let selected = null
    node.on('click', (event, d) => {
      event.stopPropagation()
      if (editable && event.shiftKey && onDeleteNode) {
        onDeleteNode(d.id)
        return
      }
      selected = d.id
      const connected = new Set([d.id])
      simLinks.forEach((l) => {
        const s = l.source.id ?? l.source
        const t = l.target.id ?? l.target
        if (s === d.id) connected.add(t)
        if (t === d.id) connected.add(s)
      })
      node.attr('opacity', (n) => (connected.has(n.id) ? 1 : 0.25))
      link.attr('opacity', (l) => {
        const s = l.source.id ?? l.source
        const t = l.target.id ?? l.target
        return s === d.id || t === d.id ? 1 : 0.15
      })
      label.attr('opacity', (n) => (connected.has(n.id) ? 1 : 0.3))
    })

    svg.on('click', () => {
      selected = null
      node.attr('opacity', 1)
      link.attr('opacity', 1)
      label.attr('opacity', 1)
    })

    simulation.on('tick', () => {
      link
        .attr('x1', (d) => d.source.x)
        .attr('y1', (d) => d.source.y)
        .attr('x2', (d) => d.target.x)
        .attr('y2', (d) => d.target.y)
      node.attr('cx', (d) => d.x).attr('cy', (d) => d.y)
      label.attr('x', (d) => d.x).attr('y', (d) => d.y)
    })

    return () => simulation.stop()
  }, [nodes, edges, targetId, parentIds, auditScores, editable, onAddEdge, onDeleteNode])

  return (
    <div className="w-full h-full">
      <svg ref={svgRef} className="w-full h-full bg-axiom-panel/40 rounded-lg" />
    </div>
  )
}
