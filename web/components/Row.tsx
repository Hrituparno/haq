import { day, type Case } from "@/lib/api";
import { isShop, label, title, tone } from "@/lib/cases";
import { Icon } from "./Icon";

export function Avatar({ c, big }: { c: Case; big?: boolean }) {
  const name = title(c);
  const hue = c.party ? [...name].reduce((n, x) => n + x.charCodeAt(0), 0) % 6 : 0;
  const initials = c.party && !name.includes("@") ? name.split(/\s+/).slice(0, 2).map((w) => w[0]).join("").toUpperCase() : null;
  return <span className={`avatar a${hue}${big ? " big" : ""}`} aria-hidden="true">
    {initials ?? <Icon name={isShop(c) ? "bag" : c.kind === "upi_merchant" ? "shop" : "person"} size={big ? 32 : 24} />}</span>;
}

export const Row = ({ c, active }: { c: Case; active?: boolean }) => (
  <li><a className="row" href={`#case-${c.id}`} aria-current={active || undefined}>
    <Avatar c={c} />
    <span className="row-main"><b>{title(c)}</b><span>{c.sample && "Sample: "}{isShop(c) ? "Refund" : "Failed UPI"}, {day(c.event_date).replace(/ \d{4}$/, "")}</span></span>
    <span className="row-end"><b>{c.amount ?? "₹ ?"}</b><span className={tone(c)}>{label(c)}</span></span>
  </a></li>
);
