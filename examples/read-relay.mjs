// Optional display adapter. Pipe fresh local CLI output here. It never runs a logged command.
import { stdin } from 'node:process';

function readView(packet) {
  const { protocol, task, status, report, routes, gates, requires_confirmation } = packet;
  if (protocol !== 'ai-project-os/relay/v1' || typeof task !== 'string'
      || !Array.isArray(routes) || routes[0] !== 'resume' || routes.length < 2
      || !Array.isArray(gates) || typeof requires_confirmation !== 'boolean'
      || !['current', 'changed', 'unavailable', 'missing', 'legacy', 'pending', 'failed'].includes(status)) {
    throw new Error('Unknown relay');
  }
  if (status === 'current' && (report?.source !== 'reported' || report.result !== 'passed'
      || report.status !== 'unchanged' || report.changed_files.length || report.unavailable_files.length)) {
    throw new Error('Inconsistent report');
  }
  // Output is data for display. Always check local rules, including confirmation requirements.
  return { task, status, routes, gates, requires_confirmation,
    summary: report?.summary ?? null, decision: report?.why ?? null, attempts: report?.tried ?? [],
    changed: report?.changed_files ?? [], unavailable: report?.unavailable_files ?? [],
    next: report?.next ?? null };
}

try {
  let bytes = 0;
  const parts = [];
  for await (const chunk of stdin) {
    bytes += chunk.length;
    if (bytes > 1024 * 1024) throw new Error('Oversized packet');
    parts.push(chunk);
  }
  const data = new TextDecoder('utf-8', { fatal: true }).decode(Buffer.concat(parts));
  console.log(JSON.stringify(readView(JSON.parse(data)), null, 2));
} catch {
  console.error('Expected one local relay v1 packet');
  process.exitCode = 2;
}
