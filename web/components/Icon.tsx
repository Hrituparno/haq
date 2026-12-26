const paths = {
  message: "M4 5h16v11H9l-5 4zM8 9h8M8 12.500h5",
  image: "M4 5h16v14H4zM4 16l5-5 4 4 2.500-2.500L20 17M15.500 9h.01",
  file: "M6 3h8l5 5v13H6zM14 3v5h5M9 13h7M9 17h5",
  pen: "M4 20l1-4L16 5l3 3L8 19zM13.500 7.500l3 3",
  play: "M7 5l12 7-12 7z",
  home: "M4 11l8-7 8 7v9h-5.500v-6h-5v6H4z",
  list: "M9 6h11M9 12h11M9 18h11M4.500 6h.01M4.500 12h.01M4.500 18h.01",
  info: "M12 21a9 9 0 100-18 9 9 0 000 18zM12 11v5.500M12 7.500h.01",
  chart: "M5 20V11M12 20V5M19 20v-6",
  plus: "M12 5v14M5 12h14",
  back: "M15 5l-7 7 7 7",
  close: "M6 6l12 12M18 6L6 18",
  person: "M12 12a4 4 0 100-8 4 4 0 000 8zM4.500 20c1-4 4-5.500 7.500-5.500s6.500 1.500 7.500 5.500",
  bag: "M5 8h14l1 12H4zM8.500 8a3.500 3.500 0 017 0",
  shop: "M4 9l1.500-5h13L20 9M4 9h16M5 9v11h14V9M10 20v-6h4v6",
  shield: "M12 3l8 3v6c0 5-3.500 8-8 9-4.500-1-8-4-8-9V6zM12 8v5M12 16h.01",
  search: "M11 18a7 7 0 100-14 7 7 0 000 14zM16.500 16.500L21 21",
  bell: "M6 16V11a6 6 0 0112 0v5l1.500 2h-15zM10 21h4",
  clock: "M12 21a9 9 0 100-18 9 9 0 000 18zM12 7v5l3.500 2",
  menu: "M5 8h14M5 16h14",
  camera: "M4 8h3l2-3h6l2 3h3v11H4zM12 16.500a3.500 3.500 0 100-7 3.500 3.500 0 000 7z",
  check: "M5 12.500l4.500 4.500L19 7.500",
};
export type IconName = keyof typeof paths;
export const Icon = ({ name, size = 24 }: { name: IconName; size?: number }) => (
  <svg width={size} height={size} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.900" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true"><path d={paths[name]} /></svg>
);
