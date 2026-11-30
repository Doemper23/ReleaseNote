import { test } from "node:test";
import assert from "node:assert/strict";
import nacl from "tweetnacl";
import { isDue, localParts, nextRunLabel, parseHHMM } from "../src/schedule.ts";
import { cleanRecipients } from "../src/validate.ts";
import { b64decode, b64encode, seal, sealedNonce } from "../src/sealedbox.ts";

test("Budapest helyi idő télen (UTC+1) és nyáron (UTC+2)", () => {
  assert.equal(localParts(new Date("2026-12-01T06:00:00Z")).hhmm, "07:00");
  assert.equal(localParts(new Date("2026-07-01T05:00:00Z")).hhmm, "07:00");
  assert.equal(localParts(new Date("2026-12-31T23:30:00Z")).date, "2027-01-01");
});

test("isDue: időpont előtt nem, utána igen, naponta egyszer, utolérési ablakkal", () => {
  const at = (iso: string) => new Date(iso);
  assert.equal(isDue(at("2026-12-01T05:55:00Z"), "07:00", null), false);
  assert.equal(isDue(at("2026-12-01T06:00:00Z"), "07:00", null), true);
  assert.equal(isDue(at("2026-12-01T06:40:00Z"), "07:00", null), true);
  assert.equal(isDue(at("2026-12-01T06:05:00Z"), "07:00", "2026-12-01"), false);
  assert.equal(isDue(at("2026-12-01T09:00:00Z"), "07:00", null), false);
  assert.equal(isDue(at("2026-12-01T06:05:00Z"), "07:00", null, false), false);
  assert.equal(isDue(at("2026-07-01T05:00:00Z"), "07:00", "2026-06-30"), true);
});

test("parseHHMM és nextRunLabel", () => {
  assert.equal(parseHHMM("07:30"), 450);
  assert.equal(parseHHMM("7:30"), null);
  assert.equal(parseHHMM("24:00"), null);
  assert.equal(nextRunLabel(new Date("2026-12-01T05:00:00Z"), "07:00", null), "ma 07:00");
  assert.equal(nextRunLabel(new Date("2026-12-01T07:00:00Z"), "07:00", "2026-12-01"), "holnap 07:00");
});

test("címzettek validálása", () => {
  assert.deepEqual(cleanRecipients([" A@b.hu ", "a@b.hu", "c@d.com"]), ["a@b.hu", "c@d.com"]);
  assert.throws(() => cleanRecipients([]));
  assert.throws(() => cleanRecipients(["nem-email"]));
});

test("sealed box visszafejthető a címzett titkos kulcsával (Buffer nélkül)", () => {
  const kp = nacl.box.keyPair();
  const sealed = b64decode(seal("titok-123", b64encode(kp.publicKey)));
  const epk = sealed.slice(0, 32);
  const opened = nacl.box.open(sealed.slice(32), sealedNonce(epk, kp.publicKey), epk, kp.secretKey);
  assert.equal(new TextDecoder().decode(opened!), "titok-123");
});
