const fs = require("fs");
const path = require("path");
require("dotenv").config();
const config = require("../config");
const { initDb } = require("./index");

const dbPath = path.resolve(config.db.path);
if (fs.existsSync(dbPath)) {
  fs.unlinkSync(dbPath);
  console.log("Database deleted:", dbPath);
}

async function main() {
  await initDb();
  console.log("Fresh database created.");
  process.exit(0);
}
main();
