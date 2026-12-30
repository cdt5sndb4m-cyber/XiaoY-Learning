"use strict";
// No material is evaluated as code. Only the reviewed, fixed sibling is loaded.
const fs = require("node:fs");
const path = require("node:path");
const {createHash} = require("node:crypto");
const parser = path.resolve(__dirname, "..", "界面", "lecture.js");
const hash = "5cd24ce11b2211b3dda829efd0eb50bc0c0141de83883f610c04907bd6efe849";
function run() {
  if (createHash("sha256").update(fs.readFileSync(parser,"utf8").replace(/\r\n/g,"\n")).digest("hex") !== hash)
    throw Error("讲义解析器版本变化，请复核后更新适配器。");
  const Lecture = require(parser);
  const source = fs.readFileSync(0, "utf8");
  const result = Lecture.read(source, JSON.stringify(Lecture.parse(source)));
  if (result.version !== "xiaoy.lecture/1") throw Error("结构协议不兼容。");
  process.stdout.write(JSON.stringify({ok:true, result}));
}
try { run(); }
catch (e) {
  process.stdout.write(JSON.stringify({ok:false, message:e.code ? "未能读取既有解析器。" : e.message}));
}
