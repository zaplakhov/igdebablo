import { existsSync, readFileSync } from 'node:fs';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';

const repoRoot = dirname(dirname(fileURLToPath(import.meta.url)));

const requiredFiles = [
  'src/lib/api.ts',
  'src/lib/api/index.ts',
  'src/lib/api/client.ts',
  'src/lib/api/auth.ts',
  'src/lib/api/dashboard.ts',
  'src/lib/api/wildberries.ts',
  'src/lib/api/cost-prices.ts',
  'src/lib/api/telegram.ts',
  'src/lib/api/notifications.ts',
  'src/lib/api/users.ts',
  'src/lib/api/admin-dashboard.ts',
  'src/lib/api/settings.ts',
  'src/types/api-contract.ts',
  'src/types/api/index.ts',
  'src/types/api/auth.ts',
  'src/types/api/wildberries.ts',
  'src/types/api/dashboard.ts',
  'src/types/api/cost-prices.ts',
  'src/types/api/telegram.ts',
  'src/types/api/notifications.ts',
  'src/types/api/users.ts',
  'src/types/api/admin-dashboard.ts',
  'src/types/api/settings.ts',
];

const failures = [];

function readProjectFile(path) {
  return readFileSync(join(repoRoot, path), 'utf8');
}

function lineCount(contents) {
  return contents.trimEnd().split('\n').length;
}

for (const path of requiredFiles) {
  if (!existsSync(join(repoRoot, path))) {
    failures.push(`Нет обязательного файла: ${path}`);
  }
}

if (existsSync(join(repoRoot, 'src/lib/api.ts'))) {
  const facade = readProjectFile('src/lib/api.ts');
  const facadeLines = lineCount(facade);

  if (facadeLines > 80) {
    failures.push(`src/lib/api.ts должен быть тонким фасадом до 80 строк, сейчас ${facadeLines}`);
  }

  if (facade.includes('fetch(') || /['"`]\/api\//.test(facade)) {
    failures.push('src/lib/api.ts не должен содержать transport-логику или endpoint paths');
  }
}

if (existsSync(join(repoRoot, 'src/types/api-contract.ts'))) {
  const contractFacade = readProjectFile('src/types/api-contract.ts');
  const contractLines = lineCount(contractFacade);

  if (contractLines > 80) {
    failures.push(`src/types/api-contract.ts должен быть тонким фасадом до 80 строк, сейчас ${contractLines}`);
  }

  for (const legacyType of ['interface SalesData', 'interface DashboardKPIs']) {
    if (contractFacade.includes(legacyType)) {
      failures.push(`src/types/api-contract.ts содержит legacy-тип: ${legacyType}`);
    }
  }
}

if (failures.length > 0) {
  console.error('API boundary check failed:');
  for (const failure of failures) {
    console.error(`- ${failure}`);
  }
  process.exit(1);
}

console.log('API boundary check passed.');
