import fs from 'fs';
import path from 'path';
import WalkthroughView from './WalkthroughView';

// Render at request time so edits to DEMO.md show up without a rebuild.
export const dynamic = 'force-dynamic';

// DEMO.md lives at the repo root, one level above the web/ app.
function loadWalkthrough(): string {
  const candidates = [
    path.join(process.cwd(), '..', 'DEMO.md'),
    path.join(process.cwd(), 'DEMO.md'),
  ];
  for (const p of candidates) {
    try {
      return fs.readFileSync(p, 'utf8');
    } catch {
      /* try next */
    }
  }
  return '# Walkthrough\n\nCould not load `DEMO.md`. It should be at the repository root.';
}

export default function WalkthroughPage() {
  return <WalkthroughView markdown={loadWalkthrough()} />;
}
