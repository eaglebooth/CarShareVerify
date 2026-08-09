export type RentalState = {
  id: string;
  owner: string;
  renter: string;
  vehicle: string;
  return_rule: string;
  policy_url: string;
  policy_digest: string;
  pickup_owner_url: string;
  pickup_renter_url: string;
  return_owner_url: string;
  return_renter_url: string;
  deposit: string;
  minor_deduction: string;
  major_deduction: string;
  status: string;
  decision: string;
  fuel: string;
  cleanliness: string;
  damage: string;
  timing: string;
  reason: string;
  owner_recovery: string;
  renter_recovery: string;
};

export type GlobalState = {
  active_escrow: string;
  rental_count: string;
  total_owner_paid: string;
  total_received: string;
  total_renter_refunded: string;
  total_transferred: string;
};

export const shortAddress = (value: string) => value ? `${value.slice(0, 6)}...${value.slice(-4)}` : "Not deployed";
