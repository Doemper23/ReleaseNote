// libsodium crypto_box_seal kompatibilis titkosítás (GitHub Actions secrets API-hoz).
// sealed box = efemer kulcspár; nonce = BLAKE2b-192(epk || pk); kimenet = epk || box(msg)
import nacl from "tweetnacl";
import blake from "blakejs";

export function b64decode(s: string): Uint8Array {
  const bin = atob(s);
  const out = new Uint8Array(bin.length);
  for (let i = 0; i < bin.length; i++) out[i] = bin.charCodeAt(i);
  return out;
}

export function b64encode(u: Uint8Array): string {
  let s = "";
  for (const b of u) s += String.fromCharCode(b);
  return btoa(s);
}

export function sealedNonce(epk: Uint8Array, pk: Uint8Array): Uint8Array {
  const input = new Uint8Array(epk.length + pk.length);
  input.set(epk, 0);
  input.set(pk, epk.length);
  return blake.blake2b(input, undefined, nacl.box.nonceLength);
}

export function seal(message: string, publicKeyB64: string): string {
  const pk = b64decode(publicKeyB64);
  const eph = nacl.box.keyPair();
  const nonce = sealedNonce(eph.publicKey, pk);
  const boxed = nacl.box(new TextEncoder().encode(message), nonce, pk, eph.secretKey);
  const out = new Uint8Array(eph.publicKey.length + boxed.length);
  out.set(eph.publicKey, 0);
  out.set(boxed, eph.publicKey.length);
  return b64encode(out);
}
