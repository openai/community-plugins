import assert from "node:assert/strict";
import test from "node:test";
import { manifest, name, read, skill } from "../support/package.mjs";

test("the first prompt selects the installed skill and requests a read-only start", () => {
  const prompt = manifest.interface.defaultPrompt[0];
  const metadata = read("skills/cross-post-video/agents/openai.yaml");
  assert.match(skill, /^---\r?\nname: cross-post-video\r?\ndescription: .+\r?\n---/);
  assert.ok(prompt.includes("$" + name + ":cross-post-video"));
  assert.match(prompt, /list my connected accounts/i);
  assert.match(prompt, /do not publish or connect/i);
  assert.ok(read("README.md").includes(prompt));
  assert.ok(metadata.includes("default_prompt: " + JSON.stringify(prompt)));
  assert.match(metadata, /^  allow_implicit_invocation: false$/m);
});

test("the workflow separates inspection, validation and approved creation", () => {
  const sections = skill.split(/^## /m);
  assert.equal(sections.length, 4);
  const [, inspect, preview, publish] = sections;
  assert.match(inspect, /taisly_auth_status/);
  assert.match(inspect, /taisly_platforms_list/);
  assert.match(preview, /public, directly downloadable HTTPS/);
  assert.match(preview, /taisly_reposts_list[\s\S]+taisly_platform_schema[\s\S]+taisly_posts_validate/);
  assert.doesNotMatch(inspect, /taisly_uploads_create|taisly_posts_validate/);
  assert.doesNotMatch(inspect + preview, /taisly_posts_create|confirmed: true/);
  assert.match(publish, /explicit user approval[\s\S]+taisly_posts_create[\s\S]+confirmed: true/);
  assert.match(publish, /historyId[\s\S]+taisly_posts_status/);
  assert.match(publish, /timeout[\s\S]+taisly_posts_list[\s\S]+never retry automatically/i);
  assert.doesNotMatch(skill, /taisly_(?:agent_|reposts_create|platform_connect_)/);
});

test("validation and publishing use one approved media source", () => {
  const [, , preview, publish] = skill.split(/^## /m);
  assert.match(preview, /exactly one video source/);
  assert.match(preview, /public, directly downloadable HTTPS[\s\S]*`videoUrl`/);
  assert.match(preview, /selected chat attachment[\s\S]*`video`/);
  assert.match(preview, /taisly_uploads_create[\s\S]*upload box[\s\S]*uploadUrl[\s\S]*Wait for the upload[\s\S]*uploadId[\s\S]*taisly_posts_validate/);
  assert.match(preview, /one post[\s\S]*expired, stop/);
  assert.match(publish, /replacement video[\s\S]*repeat validation[\s\S]*request approval again/);
  assert.match(publish, /taisly_posts_create[\s\S]*same validated video source/);
});
