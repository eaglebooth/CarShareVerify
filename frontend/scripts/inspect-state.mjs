import { createClient } from "genlayer-js";
import { studionet } from "genlayer-js/chains";

const address = process.env.CONTRACT_ADDRESS;
if (!address) throw new Error("Missing CONTRACT_ADDRESS");

const client = createClient({ chain: studionet });
const readJson = async (functionName, args = []) =>
  JSON.parse(await client.readContract({ address, functionName, args }));

const state = await readJson("get_state");
const rentals = [];
for (let id = 0; id < Number(state.rental_count); id += 1) {
  rentals.push(await readJson("get_rental", [BigInt(id)]));
}

process.stdout.write(`${JSON.stringify({ address, state, rentals }, null, 2)}\n`);
