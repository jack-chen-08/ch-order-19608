// 运行时配置：全部来自环境变量与 RULES_FILE，不在代码里写死任何阈值。
import fs from 'node:fs';
import path from 'node:path';

export function dataDir() {
  return path.resolve(process.env.DATA_DIR || './data');
}

export function rulesPath() {
  if (process.env.RULES_FILE) return path.resolve(process.env.RULES_FILE);
  return path.join(dataDir(), 'rules.json');
}

export function nowIso() {
  return process.env.NOW || new Date().toISOString();
}

export function readJson(file) {
  return JSON.parse(fs.readFileSync(file, 'utf8'));
}
