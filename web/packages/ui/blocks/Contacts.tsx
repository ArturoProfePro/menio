import type { ContactsBlock } from "../schema/blocks";

export function Contacts({ title, address, phone, hours, mapUrl }: ContactsBlock) {
  return (
    <section data-block="contacts">
      <h2>{title ?? "Контакты"}</h2>
      <address>
        {address ? <p>{address}</p> : null}
        {phone ? <p>{phone}</p> : null}
        {hours ? <p>{hours}</p> : null}
        {mapUrl ? <a href={mapUrl}>На карте</a> : null}
      </address>
    </section>
  );
}
