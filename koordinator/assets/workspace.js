// Icons from Lucide 0.468.0
/* ISC License

Copyright (c) for portions of Lucide are held by Cole Bemis 2013-2022 as part of Feather (MIT). All other copyright (c) for Lucide are held by Lucide Contributors 2022.

Permission to use, copy, modify, and/or distribute this software for any
purpose with or without fee is hereby granted, provided that the above
copyright notice and this permission notice appear in all copies.

THE SOFTWARE IS PROVIDED "AS IS" AND THE AUTHOR DISCLAIMS ALL WARRANTIES
WITH REGARD TO THIS SOFTWARE INCLUDING ALL IMPLIED WARRANTIES OF
MERCHANTABILITY AND FITNESS. IN NO EVENT SHALL THE AUTHOR BE LIABLE FOR
ANY SPECIAL, DIRECT, INDIRECT, OR CONSEQUENTIAL DAMAGES OR ANY DAMAGES
WHATSOEVER RESULTING FROM LOSS OF USE, DATA OR PROFITS, WHETHER IN AN
ACTION OF CONTRACT, NEGLIGENCE OR OTHER TORTIOUS ACTION, ARISING OUT OF
OR IN CONNECTION WITH THE USE OR PERFORMANCE OF THIS SOFTWARE.
*/
(() => {
const symbols = {
  "Save": "<svg xmlns=\"http://www.w3.org/2000/svg\" width=\"24\" height=\"24\" viewBox=\"0 0 24 24\" fill=\"none\" stroke=\"currentColor\" stroke-width=\"2\" stroke-linecap=\"round\" stroke-linejoin=\"round\"><path d=\"M15.2 3a2 2 0 0 1 1.4.6l3.8 3.8a2 2 0 0 1 .6 1.4V19a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2z\"></path><path d=\"M17 21v-7a1 1 0 0 0-1-1H8a1 1 0 0 0-1 1v7\"></path><path d=\"M7 3v4a1 1 0 0 0 1 1h7\"></path></svg>",
  "Quote": "<svg xmlns=\"http://www.w3.org/2000/svg\" width=\"24\" height=\"24\" viewBox=\"0 0 24 24\" fill=\"none\" stroke=\"currentColor\" stroke-width=\"2\" stroke-linecap=\"round\" stroke-linejoin=\"round\"><path d=\"M16 3a2 2 0 0 0-2 2v6a2 2 0 0 0 2 2 1 1 0 0 1 1 1v1a2 2 0 0 1-2 2 1 1 0 0 0-1 1v2a1 1 0 0 0 1 1 6 6 0 0 0 6-6V5a2 2 0 0 0-2-2z\"></path><path d=\"M5 3a2 2 0 0 0-2 2v6a2 2 0 0 0 2 2 1 1 0 0 1 1 1v1a2 2 0 0 1-2 2 1 1 0 0 0-1 1v2a1 1 0 0 0 1 1 6 6 0 0 0 6-6V5a2 2 0 0 0-2-2z\"></path></svg>",
  "ListChecks": "<svg xmlns=\"http://www.w3.org/2000/svg\" width=\"24\" height=\"24\" viewBox=\"0 0 24 24\" fill=\"none\" stroke=\"currentColor\" stroke-width=\"2\" stroke-linecap=\"round\" stroke-linejoin=\"round\"><path d=\"m3 17 2 2 4-4\"></path><path d=\"m3 7 2 2 4-4\"></path><path d=\"M13 6h8\"></path><path d=\"M13 12h8\"></path><path d=\"M13 18h8\"></path></svg>",
  "ListOrdered": "<svg xmlns=\"http://www.w3.org/2000/svg\" width=\"24\" height=\"24\" viewBox=\"0 0 24 24\" fill=\"none\" stroke=\"currentColor\" stroke-width=\"2\" stroke-linecap=\"round\" stroke-linejoin=\"round\"><path d=\"M10 12h11\"></path><path d=\"M10 18h11\"></path><path d=\"M10 6h11\"></path><path d=\"M4 10h2\"></path><path d=\"M4 6h1v4\"></path><path d=\"M6 18H4c0-1 2-2 2-3s-1-1.5-2-1\"></path></svg>",
  "Italic": "<svg xmlns=\"http://www.w3.org/2000/svg\" width=\"24\" height=\"24\" viewBox=\"0 0 24 24\" fill=\"none\" stroke=\"currentColor\" stroke-width=\"2\" stroke-linecap=\"round\" stroke-linejoin=\"round\"><line x1=\"19\" x2=\"10\" y1=\"4\" y2=\"4\"></line><line x1=\"14\" x2=\"5\" y1=\"20\" y2=\"20\"></line><line x1=\"15\" x2=\"9\" y1=\"4\" y2=\"20\"></line></svg>",
  "Bold": "<svg xmlns=\"http://www.w3.org/2000/svg\" width=\"24\" height=\"24\" viewBox=\"0 0 24 24\" fill=\"none\" stroke=\"currentColor\" stroke-width=\"2\" stroke-linecap=\"round\" stroke-linejoin=\"round\"><path d=\"M6 12h9a4 4 0 0 1 0 8H7a1 1 0 0 1-1-1V5a1 1 0 0 1 1-1h7a4 4 0 0 1 0 8\"></path></svg>",
  "Heading2": "<svg xmlns=\"http://www.w3.org/2000/svg\" width=\"24\" height=\"24\" viewBox=\"0 0 24 24\" fill=\"none\" stroke=\"currentColor\" stroke-width=\"2\" stroke-linecap=\"round\" stroke-linejoin=\"round\"><path d=\"M4 12h8\"></path><path d=\"M4 18V6\"></path><path d=\"M12 18V6\"></path><path d=\"M21 18h-4c0-4 4-3 4-6 0-1.5-2-2.5-4-1\"></path></svg>",
  "Inbox": "<svg xmlns=\"http://www.w3.org/2000/svg\" width=\"24\" height=\"24\" viewBox=\"0 0 24 24\" fill=\"none\" stroke=\"currentColor\" stroke-width=\"2\" stroke-linecap=\"round\" stroke-linejoin=\"round\"><polyline points=\"22 12 16 12 14 15 10 15 8 12 2 12\"></polyline><path d=\"M5.45 5.11 2 12v6a2 2 0 0 0 2 2h16a2 2 0 0 0 2-2v-6l-3.45-6.89A2 2 0 0 0 16.76 4H7.24a2 2 0 0 0-1.79 1.11z\"></path></svg>",
  "CircleCheckBig": "<svg xmlns=\"http://www.w3.org/2000/svg\" width=\"24\" height=\"24\" viewBox=\"0 0 24 24\" fill=\"none\" stroke=\"currentColor\" stroke-width=\"2\" stroke-linecap=\"round\" stroke-linejoin=\"round\"><path d=\"M21.801 10A10 10 0 1 1 17 3.335\"></path><path d=\"m9 11 3 3L22 4\"></path></svg>",
  "Scale": "<svg xmlns=\"http://www.w3.org/2000/svg\" width=\"24\" height=\"24\" viewBox=\"0 0 24 24\" fill=\"none\" stroke=\"currentColor\" stroke-width=\"2\" stroke-linecap=\"round\" stroke-linejoin=\"round\"><path d=\"m16 16 3-8 3 8c-.87.65-1.92 1-3 1s-2.13-.35-3-1Z\"></path><path d=\"m2 16 3-8 3 8c-.87.65-1.92 1-3 1s-2.13-.35-3-1Z\"></path><path d=\"M7 21h10\"></path><path d=\"M12 3v18\"></path><path d=\"M3 7h2c2 0 5-1 7-2 2 1 5 2 7 2h2\"></path></svg>",
  "ClipboardCheck": "<svg xmlns=\"http://www.w3.org/2000/svg\" width=\"24\" height=\"24\" viewBox=\"0 0 24 24\" fill=\"none\" stroke=\"currentColor\" stroke-width=\"2\" stroke-linecap=\"round\" stroke-linejoin=\"round\"><rect width=\"8\" height=\"4\" x=\"8\" y=\"2\" rx=\"1\" ry=\"1\"></rect><path d=\"M16 4h2a2 2 0 0 1 2 2v14a2 2 0 0 1-2 2H6a2 2 0 0 1-2-2V6a2 2 0 0 1 2-2h2\"></path><path d=\"m9 14 2 2 4-4\"></path></svg>",
  "Layers": "<svg xmlns=\"http://www.w3.org/2000/svg\" width=\"24\" height=\"24\" viewBox=\"0 0 24 24\" fill=\"none\" stroke=\"currentColor\" stroke-width=\"2\" stroke-linecap=\"round\" stroke-linejoin=\"round\"><path d=\"M12.83 2.18a2 2 0 0 0-1.66 0L2.6 6.08a1 1 0 0 0 0 1.83l8.58 3.91a2 2 0 0 0 1.66 0l8.58-3.9a1 1 0 0 0 0-1.83z\"></path><path d=\"M2 12a1 1 0 0 0 .58.91l8.6 3.91a2 2 0 0 0 1.65 0l8.58-3.9A1 1 0 0 0 22 12\"></path><path d=\"M2 17a1 1 0 0 0 .58.91l8.6 3.91a2 2 0 0 0 1.65 0l8.58-3.9A1 1 0 0 0 22 17\"></path></svg>",
  "MessagesSquare": "<svg xmlns=\"http://www.w3.org/2000/svg\" width=\"24\" height=\"24\" viewBox=\"0 0 24 24\" fill=\"none\" stroke=\"currentColor\" stroke-width=\"2\" stroke-linecap=\"round\" stroke-linejoin=\"round\"><path d=\"M14 9a2 2 0 0 1-2 2H6l-4 4V4a2 2 0 0 1 2-2h8a2 2 0 0 1 2 2z\"></path><path d=\"M18 9h2a2 2 0 0 1 2 2v11l-4-4h-6a2 2 0 0 1-2-2v-1\"></path></svg>",
  "Archive": "<svg xmlns=\"http://www.w3.org/2000/svg\" width=\"24\" height=\"24\" viewBox=\"0 0 24 24\" fill=\"none\" stroke=\"currentColor\" stroke-width=\"2\" stroke-linecap=\"round\" stroke-linejoin=\"round\"><rect width=\"20\" height=\"5\" x=\"2\" y=\"3\" rx=\"1\"></rect><path d=\"M4 8v11a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8\"></path><path d=\"M10 12h4\"></path></svg>",
  "BookOpen": "<svg xmlns=\"http://www.w3.org/2000/svg\" width=\"24\" height=\"24\" viewBox=\"0 0 24 24\" fill=\"none\" stroke=\"currentColor\" stroke-width=\"2\" stroke-linecap=\"round\" stroke-linejoin=\"round\"><path d=\"M12 7v14\"></path><path d=\"M3 18a1 1 0 0 1-1-1V4a1 1 0 0 1 1-1h5a4 4 0 0 1 4 4 4 4 0 0 1 4-4h5a1 1 0 0 1 1 1v13a1 1 0 0 1-1 1h-6a3 3 0 0 0-3 3 3 3 0 0 0-3-3z\"></path></svg>",
  "Flag": "<svg xmlns=\"http://www.w3.org/2000/svg\" width=\"24\" height=\"24\" viewBox=\"0 0 24 24\" fill=\"none\" stroke=\"currentColor\" stroke-width=\"2\" stroke-linecap=\"round\" stroke-linejoin=\"round\"><path d=\"M4 15s1-1 4-1 5 2 8 2 4-1 4-1V3s-1 1-4 1-5-2-8-2-4 1-4 1z\"></path><line x1=\"4\" x2=\"4\" y1=\"22\" y2=\"15\"></line></svg>",
  "Users": "<svg xmlns=\"http://www.w3.org/2000/svg\" width=\"24\" height=\"24\" viewBox=\"0 0 24 24\" fill=\"none\" stroke=\"currentColor\" stroke-width=\"2\" stroke-linecap=\"round\" stroke-linejoin=\"round\"><path d=\"M16 21v-2a4 4 0 0 0-4-4H6a4 4 0 0 0-4 4v2\"></path><circle cx=\"9\" cy=\"7\" r=\"4\"></circle><path d=\"M22 21v-2a4 4 0 0 0-3-3.87\"></path><path d=\"M16 3.13a4 4 0 0 1 0 7.75\"></path></svg>",
  "History": "<svg xmlns=\"http://www.w3.org/2000/svg\" width=\"24\" height=\"24\" viewBox=\"0 0 24 24\" fill=\"none\" stroke=\"currentColor\" stroke-width=\"2\" stroke-linecap=\"round\" stroke-linejoin=\"round\"><path d=\"M3 12a9 9 0 1 0 9-9 9.75 9.75 0 0 0-6.74 2.74L3 8\"></path><path d=\"M3 3v5h5\"></path><path d=\"M12 7v5l4 2\"></path></svg>",
  "Plug": "<svg xmlns=\"http://www.w3.org/2000/svg\" width=\"24\" height=\"24\" viewBox=\"0 0 24 24\" fill=\"none\" stroke=\"currentColor\" stroke-width=\"2\" stroke-linecap=\"round\" stroke-linejoin=\"round\"><path d=\"M12 22v-5\"></path><path d=\"M9 8V2\"></path><path d=\"M15 8V2\"></path><path d=\"M18 8v5a4 4 0 0 1-4 4h-4a4 4 0 0 1-4-4V8Z\"></path></svg>",
  "Zap": "<svg xmlns=\"http://www.w3.org/2000/svg\" width=\"24\" height=\"24\" viewBox=\"0 0 24 24\" fill=\"none\" stroke=\"currentColor\" stroke-width=\"2\" stroke-linecap=\"round\" stroke-linejoin=\"round\"><path d=\"M4 14a1 1 0 0 1-.78-1.63l9.9-10.2a.5.5 0 0 1 .86.46l-1.92 6.02A1 1 0 0 0 13 10h7a1 1 0 0 1 .78 1.63l-9.9 10.2a.5.5 0 0 1-.86-.46l1.92-6.02A1 1 0 0 0 11 14z\"></path></svg>",
  "User": "<svg xmlns=\"http://www.w3.org/2000/svg\" width=\"24\" height=\"24\" viewBox=\"0 0 24 24\" fill=\"none\" stroke=\"currentColor\" stroke-width=\"2\" stroke-linecap=\"round\" stroke-linejoin=\"round\"><path d=\"M19 21v-2a4 4 0 0 0-4-4H9a4 4 0 0 0-4 4v2\"></path><circle cx=\"12\" cy=\"7\" r=\"4\"></circle></svg>",
  "Building2": "<svg xmlns=\"http://www.w3.org/2000/svg\" width=\"24\" height=\"24\" viewBox=\"0 0 24 24\" fill=\"none\" stroke=\"currentColor\" stroke-width=\"2\" stroke-linecap=\"round\" stroke-linejoin=\"round\"><path d=\"M6 22V4a2 2 0 0 1 2-2h8a2 2 0 0 1 2 2v18Z\"></path><path d=\"M6 12H4a2 2 0 0 0-2 2v6a2 2 0 0 0 2 2h2\"></path><path d=\"M18 9h2a2 2 0 0 1 2 2v9a2 2 0 0 1-2 2h-2\"></path><path d=\"M10 6h4\"></path><path d=\"M10 10h4\"></path><path d=\"M10 14h4\"></path><path d=\"M10 18h4\"></path></svg>",
  "Search": "<svg xmlns=\"http://www.w3.org/2000/svg\" width=\"24\" height=\"24\" viewBox=\"0 0 24 24\" fill=\"none\" stroke=\"currentColor\" stroke-width=\"2\" stroke-linecap=\"round\" stroke-linejoin=\"round\"><circle cx=\"11\" cy=\"11\" r=\"8\"></circle><path d=\"m21 21-4.3-4.3\"></path></svg>",
  "Plus": "<svg xmlns=\"http://www.w3.org/2000/svg\" width=\"24\" height=\"24\" viewBox=\"0 0 24 24\" fill=\"none\" stroke=\"currentColor\" stroke-width=\"2\" stroke-linecap=\"round\" stroke-linejoin=\"round\"><path d=\"M5 12h14\"></path><path d=\"M12 5v14\"></path></svg>",
  "Menu": "<svg xmlns=\"http://www.w3.org/2000/svg\" width=\"24\" height=\"24\" viewBox=\"0 0 24 24\" fill=\"none\" stroke=\"currentColor\" stroke-width=\"2\" stroke-linecap=\"round\" stroke-linejoin=\"round\"><line x1=\"4\" x2=\"20\" y1=\"12\" y2=\"12\"></line><line x1=\"4\" x2=\"20\" y1=\"6\" y2=\"6\"></line><line x1=\"4\" x2=\"20\" y1=\"18\" y2=\"18\"></line></svg>",
  "Folder": "<svg xmlns=\"http://www.w3.org/2000/svg\" width=\"24\" height=\"24\" viewBox=\"0 0 24 24\" fill=\"none\" stroke=\"currentColor\" stroke-width=\"2\" stroke-linecap=\"round\" stroke-linejoin=\"round\"><path d=\"M20 20a2 2 0 0 0 2-2V8a2 2 0 0 0-2-2h-7.9a2 2 0 0 1-1.69-.9L9.6 3.9A2 2 0 0 0 7.93 3H4a2 2 0 0 0-2 2v13a2 2 0 0 0 2 2Z\"></path></svg>",
  "ChevronsUpDown": "<svg xmlns=\"http://www.w3.org/2000/svg\" width=\"24\" height=\"24\" viewBox=\"0 0 24 24\" fill=\"none\" stroke=\"currentColor\" stroke-width=\"2\" stroke-linecap=\"round\" stroke-linejoin=\"round\"><path d=\"m7 15 5 5 5-5\"></path><path d=\"m7 9 5-5 5 5\"></path></svg>",
  "ChevronRight": "<svg xmlns=\"http://www.w3.org/2000/svg\" width=\"24\" height=\"24\" viewBox=\"0 0 24 24\" fill=\"none\" stroke=\"currentColor\" stroke-width=\"2\" stroke-linecap=\"round\" stroke-linejoin=\"round\"><path d=\"m9 18 6-6-6-6\"></path></svg>",
  "Workflow": "<svg xmlns=\"http://www.w3.org/2000/svg\" width=\"24\" height=\"24\" viewBox=\"0 0 24 24\" fill=\"none\" stroke=\"currentColor\" stroke-width=\"2\" stroke-linecap=\"round\" stroke-linejoin=\"round\"><rect width=\"8\" height=\"8\" x=\"3\" y=\"3\" rx=\"2\"></rect><path d=\"M7 11v4a2 2 0 0 0 2 2h4\"></path><rect width=\"8\" height=\"8\" x=\"13\" y=\"13\" rx=\"2\"></rect></svg>",
  "FileText": "<svg xmlns=\"http://www.w3.org/2000/svg\" width=\"24\" height=\"24\" viewBox=\"0 0 24 24\" fill=\"none\" stroke=\"currentColor\" stroke-width=\"2\" stroke-linecap=\"round\" stroke-linejoin=\"round\"><path d=\"M15 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V7Z\"></path><path d=\"M14 2v4a2 2 0 0 0 2 2h4\"></path><path d=\"M10 9H8\"></path><path d=\"M16 13H8\"></path><path d=\"M16 17H8\"></path></svg>",
  "ShieldCheck": "<svg xmlns=\"http://www.w3.org/2000/svg\" width=\"24\" height=\"24\" viewBox=\"0 0 24 24\" fill=\"none\" stroke=\"currentColor\" stroke-width=\"2\" stroke-linecap=\"round\" stroke-linejoin=\"round\"><path d=\"M20 13c0 5-3.5 7.5-7.66 8.95a1 1 0 0 1-.67-.01C7.5 20.5 4 18 4 13V6a1 1 0 0 1 1-1c2 0 4.5-1.2 6.24-2.72a1.17 1.17 0 0 1 1.52 0C14.51 3.81 17 5 19 5a1 1 0 0 1 1 1z\"></path><path d=\"m9 12 2 2 4-4\"></path></svg>",
  "Bot": "<svg xmlns=\"http://www.w3.org/2000/svg\" width=\"24\" height=\"24\" viewBox=\"0 0 24 24\" fill=\"none\" stroke=\"currentColor\" stroke-width=\"2\" stroke-linecap=\"round\" stroke-linejoin=\"round\"><path d=\"M12 8V4H8\"></path><rect width=\"16\" height=\"12\" x=\"4\" y=\"8\" rx=\"2\"></rect><path d=\"M2 14h2\"></path><path d=\"M20 14h2\"></path><path d=\"M15 13v2\"></path><path d=\"M9 13v2\"></path></svg>",
  "Terminal": "<svg xmlns=\"http://www.w3.org/2000/svg\" width=\"24\" height=\"24\" viewBox=\"0 0 24 24\" fill=\"none\" stroke=\"currentColor\" stroke-width=\"2\" stroke-linecap=\"round\" stroke-linejoin=\"round\"><polyline points=\"4 17 10 11 4 5\"></polyline><line x1=\"12\" x2=\"20\" y1=\"19\" y2=\"19\"></line></svg>",
  "Asterisk": "<svg xmlns=\"http://www.w3.org/2000/svg\" width=\"24\" height=\"24\" viewBox=\"0 0 24 24\" fill=\"none\" stroke=\"currentColor\" stroke-width=\"2\" stroke-linecap=\"round\" stroke-linejoin=\"round\"><path d=\"M12 6v12\"></path><path d=\"M17.196 9 6.804 15\"></path><path d=\"m6.804 9 10.392 6\"></path></svg>",
  "Box": "<svg xmlns=\"http://www.w3.org/2000/svg\" width=\"24\" height=\"24\" viewBox=\"0 0 24 24\" fill=\"none\" stroke=\"currentColor\" stroke-width=\"2\" stroke-linecap=\"round\" stroke-linejoin=\"round\"><path d=\"M21 8a2 2 0 0 0-1-1.73l-7-4a2 2 0 0 0-2 0l-7 4A2 2 0 0 0 3 8v8a2 2 0 0 0 1 1.73l7 4a2 2 0 0 0 2 0l7-4A2 2 0 0 0 21 16Z\"></path><path d=\"m3.3 7 8.7 5 8.7-5\"></path><path d=\"M12 22V12\"></path></svg>",
  "Clock": "<svg xmlns=\"http://www.w3.org/2000/svg\" width=\"24\" height=\"24\" viewBox=\"0 0 24 24\" fill=\"none\" stroke=\"currentColor\" stroke-width=\"2\" stroke-linecap=\"round\" stroke-linejoin=\"round\"><circle cx=\"12\" cy=\"12\" r=\"10\"></circle><polyline points=\"12 6 12 12 16 14\"></polyline></svg>",
  "Calendar": "<svg xmlns=\"http://www.w3.org/2000/svg\" width=\"24\" height=\"24\" viewBox=\"0 0 24 24\" fill=\"none\" stroke=\"currentColor\" stroke-width=\"2\" stroke-linecap=\"round\" stroke-linejoin=\"round\"><path d=\"M8 2v4\"></path><path d=\"M16 2v4\"></path><rect width=\"18\" height=\"18\" x=\"3\" y=\"4\" rx=\"2\"></rect><path d=\"M3 10h18\"></path></svg>",
  "Check": "<svg xmlns=\"http://www.w3.org/2000/svg\" width=\"24\" height=\"24\" viewBox=\"0 0 24 24\" fill=\"none\" stroke=\"currentColor\" stroke-width=\"2\" stroke-linecap=\"round\" stroke-linejoin=\"round\"><path d=\"M20 6 9 17l-5-5\"></path></svg>",
  "X": "<svg xmlns=\"http://www.w3.org/2000/svg\" width=\"24\" height=\"24\" viewBox=\"0 0 24 24\" fill=\"none\" stroke=\"currentColor\" stroke-width=\"2\" stroke-linecap=\"round\" stroke-linejoin=\"round\"><path d=\"M18 6 6 18\"></path><path d=\"m6 6 12 12\"></path></svg>",
  "ArrowRight": "<svg xmlns=\"http://www.w3.org/2000/svg\" width=\"24\" height=\"24\" viewBox=\"0 0 24 24\" fill=\"none\" stroke=\"currentColor\" stroke-width=\"2\" stroke-linecap=\"round\" stroke-linejoin=\"round\"><path d=\"M5 12h14\"></path><path d=\"m12 5 7 7-7 7\"></path></svg>",
  "ArrowUpRight": "<svg xmlns=\"http://www.w3.org/2000/svg\" width=\"24\" height=\"24\" viewBox=\"0 0 24 24\" fill=\"none\" stroke=\"currentColor\" stroke-width=\"2\" stroke-linecap=\"round\" stroke-linejoin=\"round\"><path d=\"M7 7h10v10\"></path><path d=\"M7 17 17 7\"></path></svg>",
  "HardDrive": "<svg xmlns=\"http://www.w3.org/2000/svg\" width=\"24\" height=\"24\" viewBox=\"0 0 24 24\" fill=\"none\" stroke=\"currentColor\" stroke-width=\"2\" stroke-linecap=\"round\" stroke-linejoin=\"round\"><line x1=\"22\" x2=\"2\" y1=\"12\" y2=\"12\"></line><path d=\"M5.45 5.11 2 12v6a2 2 0 0 0 2 2h16a2 2 0 0 0 2-2v-6l-3.45-6.89A2 2 0 0 0 16.76 4H7.24a2 2 0 0 0-1.79 1.11z\"></path><line x1=\"6\" x2=\"6.01\" y1=\"16\" y2=\"16\"></line><line x1=\"10\" x2=\"10.01\" y1=\"16\" y2=\"16\"></line></svg>",
  "Upload": "<svg xmlns=\"http://www.w3.org/2000/svg\" width=\"24\" height=\"24\" viewBox=\"0 0 24 24\" fill=\"none\" stroke=\"currentColor\" stroke-width=\"2\" stroke-linecap=\"round\" stroke-linejoin=\"round\"><path d=\"M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4\"></path><polyline points=\"17 8 12 3 7 8\"></polyline><line x1=\"12\" x2=\"12\" y1=\"3\" y2=\"15\"></line></svg>",
  "Download": "<svg xmlns=\"http://www.w3.org/2000/svg\" width=\"24\" height=\"24\" viewBox=\"0 0 24 24\" fill=\"none\" stroke=\"currentColor\" stroke-width=\"2\" stroke-linecap=\"round\" stroke-linejoin=\"round\"><path d=\"M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4\"></path><polyline points=\"7 10 12 15 17 10\"></polyline><line x1=\"12\" x2=\"12\" y1=\"15\" y2=\"3\"></line></svg>",
  "FolderOpen": "<svg xmlns=\"http://www.w3.org/2000/svg\" width=\"24\" height=\"24\" viewBox=\"0 0 24 24\" fill=\"none\" stroke=\"currentColor\" stroke-width=\"2\" stroke-linecap=\"round\" stroke-linejoin=\"round\"><path d=\"m6 14 1.5-2.9A2 2 0 0 1 9.24 10H20a2 2 0 0 1 1.94 2.5l-1.54 6a2 2 0 0 1-1.95 1.5H4a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h3.9a2 2 0 0 1 1.69.9l.81 1.2a2 2 0 0 0 1.67.9H18a2 2 0 0 1 2 2v2\"></path></svg>",
  "FileImage": "<svg xmlns=\"http://www.w3.org/2000/svg\" width=\"24\" height=\"24\" viewBox=\"0 0 24 24\" fill=\"none\" stroke=\"currentColor\" stroke-width=\"2\" stroke-linecap=\"round\" stroke-linejoin=\"round\"><path d=\"M15 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V7Z\"></path><path d=\"M14 2v4a2 2 0 0 0 2 2h4\"></path><circle cx=\"10\" cy=\"12\" r=\"2\"></circle><path d=\"m20 17-1.296-1.296a2.41 2.41 0 0 0-3.408 0L9 22\"></path></svg>",
  "FileArchive": "<svg xmlns=\"http://www.w3.org/2000/svg\" width=\"24\" height=\"24\" viewBox=\"0 0 24 24\" fill=\"none\" stroke=\"currentColor\" stroke-width=\"2\" stroke-linecap=\"round\" stroke-linejoin=\"round\"><path d=\"M10 12v-1\"></path><path d=\"M10 18v-2\"></path><path d=\"M10 7V6\"></path><path d=\"M14 2v4a2 2 0 0 0 2 2h4\"></path><path d=\"M15.5 22H18a2 2 0 0 0 2-2V7l-5-5H6a2 2 0 0 0-2 2v16a2 2 0 0 0 .274 1.01\"></path><circle cx=\"10\" cy=\"20\" r=\"2\"></circle></svg>",
  "FileSpreadsheet": "<svg xmlns=\"http://www.w3.org/2000/svg\" width=\"24\" height=\"24\" viewBox=\"0 0 24 24\" fill=\"none\" stroke=\"currentColor\" stroke-width=\"2\" stroke-linecap=\"round\" stroke-linejoin=\"round\"><path d=\"M15 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V7Z\"></path><path d=\"M14 2v4a2 2 0 0 0 2 2h4\"></path><path d=\"M8 13h2\"></path><path d=\"M14 13h2\"></path><path d=\"M8 17h2\"></path><path d=\"M14 17h2\"></path></svg>",
  "File": "<svg xmlns=\"http://www.w3.org/2000/svg\" width=\"24\" height=\"24\" viewBox=\"0 0 24 24\" fill=\"none\" stroke=\"currentColor\" stroke-width=\"2\" stroke-linecap=\"round\" stroke-linejoin=\"round\"><path d=\"M15 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V7Z\"></path><path d=\"M14 2v4a2 2 0 0 0 2 2h4\"></path></svg>",
  "Code": "<svg xmlns=\"http://www.w3.org/2000/svg\" width=\"24\" height=\"24\" viewBox=\"0 0 24 24\" fill=\"none\" stroke=\"currentColor\" stroke-width=\"2\" stroke-linecap=\"round\" stroke-linejoin=\"round\"><polyline points=\"16 18 22 12 16 6\"></polyline><polyline points=\"8 6 2 12 8 18\"></polyline></svg>",
  "FileCode": "<svg xmlns=\"http://www.w3.org/2000/svg\" width=\"24\" height=\"24\" viewBox=\"0 0 24 24\" fill=\"none\" stroke=\"currentColor\" stroke-width=\"2\" stroke-linecap=\"round\" stroke-linejoin=\"round\"><path d=\"M10 12.5 8 15l2 2.5\"></path><path d=\"m14 12.5 2 2.5-2 2.5\"></path><path d=\"M14 2v4a2 2 0 0 0 2 2h4\"></path><path d=\"M15 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V7z\"></path></svg>",
  "Link": "<svg xmlns=\"http://www.w3.org/2000/svg\" width=\"24\" height=\"24\" viewBox=\"0 0 24 24\" fill=\"none\" stroke=\"currentColor\" stroke-width=\"2\" stroke-linecap=\"round\" stroke-linejoin=\"round\"><path d=\"M10 13a5 5 0 0 0 7.54.54l3-3a5 5 0 0 0-7.07-7.07l-1.72 1.71\"></path><path d=\"M14 11a5 5 0 0 0-7.54-.54l-3 3a5 5 0 0 0 7.07 7.07l1.71-1.71\"></path></svg>",
  "Settings": "<svg xmlns=\"http://www.w3.org/2000/svg\" width=\"24\" height=\"24\" viewBox=\"0 0 24 24\" fill=\"none\" stroke=\"currentColor\" stroke-width=\"2\" stroke-linecap=\"round\" stroke-linejoin=\"round\"><path d=\"M12.22 2h-.44a2 2 0 0 0-2 2v.18a2 2 0 0 1-1 1.73l-.43.25a2 2 0 0 1-2 0l-.15-.08a2 2 0 0 0-2.73.73l-.22.38a2 2 0 0 0 .73 2.73l.15.1a2 2 0 0 1 1 1.72v.51a2 2 0 0 1-1 1.74l-.15.09a2 2 0 0 0-.73 2.73l.22.38a2 2 0 0 0 2.73.73l.15-.08a2 2 0 0 1 2 0l.43.25a2 2 0 0 1 1 1.73V20a2 2 0 0 0 2 2h.44a2 2 0 0 0 2-2v-.18a2 2 0 0 1 1-1.73l.43-.25a2 2 0 0 1 2 0l.15.08a2 2 0 0 0 2.73-.73l.22-.39a2 2 0 0 0-.73-2.73l-.15-.08a2 2 0 0 1-1-1.74v-.5a2 2 0 0 1 1-1.74l.15-.09a2 2 0 0 0 .73-2.73l-.22-.38a2 2 0 0 0-2.73-.73l-.15.08a2 2 0 0 1-2 0l-.43-.25a2 2 0 0 1-1-1.73V4a2 2 0 0 0-2-2z\"></path><circle cx=\"12\" cy=\"12\" r=\"3\"></circle></svg>",
  "Lock": "<svg xmlns=\"http://www.w3.org/2000/svg\" width=\"24\" height=\"24\" viewBox=\"0 0 24 24\" fill=\"none\" stroke=\"currentColor\" stroke-width=\"2\" stroke-linecap=\"round\" stroke-linejoin=\"round\"><rect width=\"18\" height=\"11\" x=\"3\" y=\"11\" rx=\"2\" ry=\"2\"></rect><path d=\"M7 11V7a5 5 0 0 1 10 0v4\"></path></svg>",
  "KeyRound": "<svg xmlns=\"http://www.w3.org/2000/svg\" width=\"24\" height=\"24\" viewBox=\"0 0 24 24\" fill=\"none\" stroke=\"currentColor\" stroke-width=\"2\" stroke-linecap=\"round\" stroke-linejoin=\"round\"><path d=\"M2.586 17.414A2 2 0 0 0 2 18.828V21a1 1 0 0 0 1 1h3a1 1 0 0 0 1-1v-1a1 1 0 0 1 1-1h1a1 1 0 0 0 1-1v-1a1 1 0 0 1 1-1h.172a2 2 0 0 0 1.414-.586l.814-.814a6.5 6.5 0 1 0-4-4z\"></path><circle cx=\"16.5\" cy=\"7.5\" r=\".5\" fill=\"currentColor\"></circle></svg>",
  "LockKeyhole": "<svg xmlns=\"http://www.w3.org/2000/svg\" width=\"24\" height=\"24\" viewBox=\"0 0 24 24\" fill=\"none\" stroke=\"currentColor\" stroke-width=\"2\" stroke-linecap=\"round\" stroke-linejoin=\"round\"><circle cx=\"12\" cy=\"16\" r=\"1\"></circle><rect x=\"3\" y=\"10\" width=\"18\" height=\"12\" rx=\"2\"></rect><path d=\"M7 10V7a5 5 0 0 1 10 0v3\"></path></svg>",
  "Eye": "<svg xmlns=\"http://www.w3.org/2000/svg\" width=\"24\" height=\"24\" viewBox=\"0 0 24 24\" fill=\"none\" stroke=\"currentColor\" stroke-width=\"2\" stroke-linecap=\"round\" stroke-linejoin=\"round\"><path d=\"M2.062 12.348a1 1 0 0 1 0-.696 10.75 10.75 0 0 1 19.876 0 1 1 0 0 1 0 .696 10.75 10.75 0 0 1-19.876 0\"></path><circle cx=\"12\" cy=\"12\" r=\"3\"></circle></svg>",
  "Pencil": "<svg xmlns=\"http://www.w3.org/2000/svg\" width=\"24\" height=\"24\" viewBox=\"0 0 24 24\" fill=\"none\" stroke=\"currentColor\" stroke-width=\"2\" stroke-linecap=\"round\" stroke-linejoin=\"round\"><path d=\"M21.174 6.812a1 1 0 0 0-3.986-3.987L3.842 16.174a2 2 0 0 0-.5.83l-1.321 4.352a.5.5 0 0 0 .623.622l4.353-1.32a2 2 0 0 0 .83-.497z\"></path><path d=\"m15 5 4 4\"></path></svg>",
  "ListFilter": "<svg xmlns=\"http://www.w3.org/2000/svg\" width=\"24\" height=\"24\" viewBox=\"0 0 24 24\" fill=\"none\" stroke=\"currentColor\" stroke-width=\"2\" stroke-linecap=\"round\" stroke-linejoin=\"round\"><path d=\"M3 6h18\"></path><path d=\"M7 12h10\"></path><path d=\"M10 18h4\"></path></svg>",
  "CircleHelp": "<svg xmlns=\"http://www.w3.org/2000/svg\" width=\"24\" height=\"24\" viewBox=\"0 0 24 24\" fill=\"none\" stroke=\"currentColor\" stroke-width=\"2\" stroke-linecap=\"round\" stroke-linejoin=\"round\"><circle cx=\"12\" cy=\"12\" r=\"10\"></circle><path d=\"M9.09 9a3 3 0 0 1 5.83 1c0 2-3 3-3 3\"></path><path d=\"M12 17h.01\"></path></svg>",
  "Database": "<svg xmlns=\"http://www.w3.org/2000/svg\" width=\"24\" height=\"24\" viewBox=\"0 0 24 24\" fill=\"none\" stroke=\"currentColor\" stroke-width=\"2\" stroke-linecap=\"round\" stroke-linejoin=\"round\"><ellipse cx=\"12\" cy=\"5\" rx=\"9\" ry=\"3\"></ellipse><path d=\"M3 5V19A9 3 0 0 0 21 19V5\"></path><path d=\"M3 12A9 3 0 0 0 21 12\"></path></svg>",
  "Network": "<svg xmlns=\"http://www.w3.org/2000/svg\" width=\"24\" height=\"24\" viewBox=\"0 0 24 24\" fill=\"none\" stroke=\"currentColor\" stroke-width=\"2\" stroke-linecap=\"round\" stroke-linejoin=\"round\"><rect x=\"16\" y=\"16\" width=\"6\" height=\"6\" rx=\"1\"></rect><rect x=\"2\" y=\"16\" width=\"6\" height=\"6\" rx=\"1\"></rect><rect x=\"9\" y=\"2\" width=\"6\" height=\"6\" rx=\"1\"></rect><path d=\"M5 16v-3a1 1 0 0 1 1-1h12a1 1 0 0 1 1 1v3\"></path><path d=\"M12 12V8\"></path></svg>",
  "UserPlus": "<svg xmlns=\"http://www.w3.org/2000/svg\" width=\"24\" height=\"24\" viewBox=\"0 0 24 24\" fill=\"none\" stroke=\"currentColor\" stroke-width=\"2\" stroke-linecap=\"round\" stroke-linejoin=\"round\"><path d=\"M16 21v-2a4 4 0 0 0-4-4H6a4 4 0 0 0-4 4v2\"></path><circle cx=\"9\" cy=\"7\" r=\"4\"></circle><line x1=\"19\" x2=\"19\" y1=\"8\" y2=\"14\"></line><line x1=\"22\" x2=\"16\" y1=\"11\" y2=\"11\"></line></svg>",
  "RefreshCw": "<svg xmlns=\"http://www.w3.org/2000/svg\" width=\"24\" height=\"24\" viewBox=\"0 0 24 24\" fill=\"none\" stroke=\"currentColor\" stroke-width=\"2\" stroke-linecap=\"round\" stroke-linejoin=\"round\"><path d=\"M3 12a9 9 0 0 1 9-9 9.75 9.75 0 0 1 6.74 2.74L21 8\"></path><path d=\"M21 3v5h-5\"></path><path d=\"M21 12a9 9 0 0 1-9 9 9.75 9.75 0 0 1-6.74-2.74L3 16\"></path><path d=\"M8 16H3v5\"></path></svg>",
  "Undo2": "<svg xmlns=\"http://www.w3.org/2000/svg\" width=\"24\" height=\"24\" viewBox=\"0 0 24 24\" fill=\"none\" stroke=\"currentColor\" stroke-width=\"2\" stroke-linecap=\"round\" stroke-linejoin=\"round\"><path d=\"M9 14 4 9l5-5\"></path><path d=\"M4 9h10.5a5.5 5.5 0 0 1 5.5 5.5a5.5 5.5 0 0 1-5.5 5.5H11\"></path></svg>",
  "List": "<svg xmlns=\"http://www.w3.org/2000/svg\" width=\"24\" height=\"24\" viewBox=\"0 0 24 24\" fill=\"none\" stroke=\"currentColor\" stroke-width=\"2\" stroke-linecap=\"round\" stroke-linejoin=\"round\"><path d=\"M3 12h.01\"></path><path d=\"M3 18h.01\"></path><path d=\"M3 6h.01\"></path><path d=\"M8 12h13\"></path><path d=\"M8 18h13\"></path><path d=\"M8 6h13\"></path></svg>",
  "CircleDot": "<svg xmlns=\"http://www.w3.org/2000/svg\" width=\"24\" height=\"24\" viewBox=\"0 0 24 24\" fill=\"none\" stroke=\"currentColor\" stroke-width=\"2\" stroke-linecap=\"round\" stroke-linejoin=\"round\"><circle cx=\"12\" cy=\"12\" r=\"10\"></circle><circle cx=\"12\" cy=\"12\" r=\"1\"></circle></svg>",
  "UserRound": "<svg xmlns=\"http://www.w3.org/2000/svg\" width=\"24\" height=\"24\" viewBox=\"0 0 24 24\" fill=\"none\" stroke=\"currentColor\" stroke-width=\"2\" stroke-linecap=\"round\" stroke-linejoin=\"round\"><circle cx=\"12\" cy=\"8\" r=\"5\"></circle><path d=\"M20 21a8 8 0 0 0-16 0\"></path></svg>",
  "SlidersHorizontal": "<svg xmlns=\"http://www.w3.org/2000/svg\" width=\"24\" height=\"24\" viewBox=\"0 0 24 24\" fill=\"none\" stroke=\"currentColor\" stroke-width=\"2\" stroke-linecap=\"round\" stroke-linejoin=\"round\"><line x1=\"21\" x2=\"14\" y1=\"4\" y2=\"4\"></line><line x1=\"10\" x2=\"3\" y1=\"4\" y2=\"4\"></line><line x1=\"21\" x2=\"12\" y1=\"12\" y2=\"12\"></line><line x1=\"8\" x2=\"3\" y1=\"12\" y2=\"12\"></line><line x1=\"21\" x2=\"16\" y1=\"20\" y2=\"20\"></line><line x1=\"12\" x2=\"3\" y1=\"20\" y2=\"20\"></line><line x1=\"14\" x2=\"14\" y1=\"2\" y2=\"6\"></line><line x1=\"8\" x2=\"8\" y1=\"10\" y2=\"14\"></line><line x1=\"16\" x2=\"16\" y1=\"18\" y2=\"22\"></line></svg>"
};
const one = (selector, root=document) => root.querySelector(selector);
const all = (selector, root=document) => Array.from(root.querySelectorAll(selector));
const tr = (en,ru) => document.documentElement.lang === 'ru' ? ru : en;
function node(tag, cls='', text='') {
  const el=document.createElement(tag);
  el.className=cls;
  el.textContent=text;
  return el;
}
function icon(name) {
  const wrap=node('span','ws-icon');
  wrap.setAttribute('aria-hidden','true');
  wrap.innerHTML=symbols[name] || symbols.File;
  return wrap;
}
function tile(name,i=0) {
  const el=node('span','ws-tile hue'+i%6);
  el.append(icon(name));
  return el;
}
function avatar(name) {
  const hue=Array.from(name).reduce((a,c)=>a+c.charCodeAt(0),0)%6;
  const el=node('span','ws-avatar hue'+hue,name.split(/[ ._-]/).slice(0,2).map(x=>x[0]||'').join('').toUpperCase());
  el.setAttribute('aria-hidden','true');
  return el;
}
function button(label,fn,cls='button secondary') {
  const el=node('button',cls,label);
  el.type='button';
  el.onclick=fn;
  return el;
}
function search(label, items, root) {
  const box=node('label','ws-find');
  const input=node('input');
  input.type='search';
  input.placeholder=label;
  input.setAttribute('aria-label',label);
  box.append(icon('Search'),input);
  root.prepend(box);
  input.oninput=()=>{
    for(const item of items) item.hidden=!item.textContent.toLowerCase().includes(input.value.toLowerCase().trim());
  };
  return input;
}
function dialog(title,content) {
  const el=node('dialog','ws-modal'), head=node('div','dialog-head');
  const close=button('',()=>el.close(),'ws-x');
  close.setAttribute('aria-label',tr('Close','Закрыть'));
  close.append(icon('X'));
  head.append(node('h2','',title),close);
  el.append(head,content);
  document.body.append(el);
  el.onclose=()=>el.remove();
  el.showModal();
  return el;
}
const rail=one('.rail'), main=one('.shell > main');
if(!rail||!main) {
  const companyForm=one('.login-card form:has(button[name=key])');
  if(companyForm){
    document.body.classList.add('ws-companies');
    const choices=all('[name=key]',companyForm);
    choices.forEach((b,i)=>{b.prepend(tile('Building2',i));b.append(icon(b.hasAttribute('aria-current')?'Check':'ChevronRight'));});
    if(choices.length>3)search(tr('Search companies','Поиск компаний'),choices,companyForm);
  }
  return;
}
const view=rail.dataset.view;
const query=new URLSearchParams(location.search);
const section=one('.desk')?query.get('section')||'runs':view;
const shell=rail.parentElement;
const labels={
  inbox:tr('Questions, reviews and updates that need your attention.','Вопросы и проверки, которые требуют внимания.'),
  documents:tr('Guides, workflows and policies your team and AI can use.','Руководства, процессы и правила для команды и ИИ.'),
  findings:tr('Track problems from the first report to a verified fix.','От сообщения о проблеме до проверки исправления.'),
  summary:tr('See who does what and which AI clients they use.','Задачи сотрудников и подключённые клиенты ИИ.'),
  events:tr('Follow changes to work, decisions and access.','История работы, решений и изменений доступа.'),
  tasks:tr('Track work from assignment to completion.','Следите за работой от постановки до завершения.'),
  questions:tr('Ask a teammate and keep the answer with the work.','Обсуждайте задачи и сохраняйте ответы коллег.'),
  decisions:tr('See what the team agreed on and why.','Договорённости команды и их обоснование.'),
  runs:tr('Check submitted work and give the author a clear next step.','Проверьте работу и укажите следующий шаг.'),
  ai:tr('Choose which models can process project data and review costs.','Выбор моделей для данных проекта и контроль расходов.'),
  drive:tr('Project files, task attachments and version history.','Файлы проекта, вложения задач и история версий.'),
  memory:tr('Keep material private or share it with selected teammates.','Храните материалы для себя или делитесь ими с коллегами.'),
  archive:tr('Revisit completed work.','Завершённые задачи проекта.'),
  connect:tr('Give your AI access to this project and manage its connections.','Подключите ИИ к проекту и управляйте доступом.'),
  team:query.get('new')==='project'
    ?tr('You will be the project lead.','Вы станете руководителем проекта.')
    :tr('Invite people, review requests and control permissions.','Приглашайте коллег, проверяйте заявки и настраивайте права.'),
  profile:tr('Manage your account across companies.','Управляйте аккаунтом во всех компаниях.')
};
const navIcons={inbox:'Inbox',tasks:'CircleCheckBig',decisions:'Scale',runs:'ClipboardCheck',drive:'HardDrive',overlaps:'Layers',questions:'MessagesSquare',archive:'Archive',documents:'BookOpen',findings:'Flag',summary:'Users',events:'History',memory:'Network',connect:'Plug',settings:'SlidersHorizontal',team:'Building2',ai:'SlidersHorizontal'};
function header(){
  const bar=one('.ws-top',shell), company=one('.companies',bar);
  const menuButton=one('.ws-menu',bar);
  function toggle(open){
    shell.classList.toggle('ws-open',open);
    menuButton.setAttribute('aria-expanded',String(open));
  }
  menuButton.onclick=()=>toggle(!shell.classList.contains('ws-open'));
  menuButton.append(icon('Menu'));
  for(const a of all('nav a',rail)){
    const params=new URL(a.href).searchParams;
    const key=params.get('section')||params.get('view')||a.pathname.split('/').pop();
    a.dataset.page=key;
    if(navIcons[key])one('svg',a)?.replaceWith(icon(navIcons[key]));
  }
  if(company){
    const summary=one('summary',company);
    summary.textContent=summary.textContent.replace('⇄','').trim();
    summary.prepend(icon('Building2'));summary.append(icon('ChevronsUpDown'));
    const pop=node('div','ws-pop');
    pop.append(...all('form,a',company));
    all('form',pop).forEach((f,i)=>{
      one('strong',f).prepend(tile('Building2',i));
      for(const b of all('button',f)){
        b.prepend(icon('Folder'));
        if(b.value===query.get('project')&&one('[name=key]',f).value===location.pathname.split('/')[2]) b.append(icon('Check'));
      }
    });
    const input=search(tr('Search companies and projects','Поиск компаний и проектов'),[],pop);
    input.oninput=()=>all('form',pop).forEach(f=>{
      const list=all('button',f);
      list.forEach(b=>b.hidden=!(one('strong',f).textContent+' '+b.value).toLowerCase().includes(input.value.toLowerCase().trim()));
      f.hidden=list.length>0&&list.every(b=>b.hidden);
    });
    input.onkeydown=e=>{if(e.key==='Enter')one('form:not([hidden]) button:not([hidden])',pop)?.click()};
    company.append(pop);
    company.ontoggle=()=>{if(company.open) input.focus()};
    company.after(icon('ChevronRight'));
  }
  const projects=one('.project-picker',bar);
  projects.prepend(icon('Folder'));
  const find=one('[data-project-search]',bar);
  if(find)find.prepend(icon('Search'));
  const profile=one('.profile a',rail);
  profile.replaceChildren(avatar(rail.dataset.user),node('span','ws-name',rail.dataset.user));
  one('.ws-name',profile).append(node('small','',profile.title));
  if(section==='profile')profile.setAttribute('aria-current','page');
  document.addEventListener('click',e=>{
    if(company&&!company.contains(e.target))company.open=false;
    if(!rail.contains(e.target)&&!menuButton.contains(e.target))toggle(false);
  });
  document.addEventListener('keydown',e=>{if(e.key==='Escape'){toggle(false);if(company)company.open=false}});
  const heading=one('h1',main);
  if(heading&&section!=='inbox'&&labels[section]&&!query.has('question')&&!query.has('task')&&!query.has('editor')&&!query.has('record')&&!query.has('context')){
    const intro=node('div','ws-intro');
    heading.before(intro);
    intro.append(heading,node('p','',labels[section]));
  }
}
header();
function tabs(entries,root,active=0) {
  const strip=node('div','ws-tabs');
  entries.forEach(([label,action],i)=>{
    const b=button(label,()=>{
      all('button',strip).forEach(el=>el.setAttribute('aria-pressed',String(el===b)));
      action();
    },'ws-tab');
    b.setAttribute('aria-pressed',String(active===i));
    strip.append(b);
  });
  root.before(strip);
  return strip;
}
function ribbon(){
  for(const wrap of all('.ribbon')){
    let waves='';
    for(let i=0;i<44;i++)waves+='<path d="M-20 '+(130-i*1.1)+' C180 '+(160-i*4.4)+' 265 '+(-110+i*7)+' 440 '+(14+i*3)+' S640 '+(150-i*5.2)+' 790 '+(-80+i*4.5)+'" stroke="#ff8b55" opacity=".8" fill="none" stroke-width="1"/>';
    wrap.innerHTML='<svg viewBox="0 0 760 112" preserveAspectRatio="none" aria-hidden="true">'+waves+'</svg>';
    wrap.append(tile('BookOpen'));
  }
}
function library(){
  ribbon();
  const catalog=one('.library .catalog');
  const add=one('.desk-documents .page-heading a.primary');
  if(add)one('main>.page-heading').append(add);
  if(!catalog)return;
  const items=all('a',catalog), input=one('input',catalog);
  let current='all';
  const refresh=()=>{
    let first=null;
    for(const el of items){
      const matches=current==='all'||(current==='draft'?el.dataset.draft==='1':el.dataset.kind===current);
      el.hidden=!matches||!el.textContent.toLowerCase().includes(input.value.trim().toLowerCase());
      if(!el.hidden&&!first) first=el;
    }
    const reader=one('.library .writer');
    const selected=one('[aria-current]',catalog);
    reader.hidden=!first||selected?.hidden;
    empty.hidden=!reader.hidden;
    empty.textContent=first?tr('Select a document to read it.','Выберите документ для просмотра.'):tr('No documents found.','Документы не найдены.');
  };
  const empty=node('div','ws-placeholder');
  empty.hidden=true;
  one('.library').append(empty);
  items.forEach(el=>{
    const [sym,i]=({process:['Workflow',0],knowledge:['FileText',4],rule:['ShieldCheck',2]})[el.dataset.kind];
    el.prepend(tile(sym,i));
    if(el.dataset.draft==='1')el.append(node('span','ws-status hue3',tr('Draft','Черновик')));
    else if(el.hasAttribute('aria-current'))el.append(icon('ChevronRight'));
  });
  input.removeAttribute('data-filter');
  input.oninput=refresh;
  const keys=['all','knowledge','process','rule','draft'];
  const titles=[tr('All documents','Все документы')+'  '+items.length,tr('Guides','Руководства'),tr('Workflows','Процессы'),tr('Policies','Правила'),tr('Drafts','Черновики')];
  tabs(titles.map((label,i)=>[label,()=>{current=keys[i];refresh()}]),one('.library'));
  const box=node('label','ws-find');
  input.before(box);box.append(icon('Search'),input);
  const info=one('.writer .writing > p.muted');
  if(info)info.prepend(avatar(info.textContent.split(' · ')[0]));
}
function editor(){
  const form=one('form.writer');
  if(!form)return;
  const text=one('textarea',form), tools=one('.format-tools',form);
  const preview=node('div','reading ws-preview');
  preview.hidden=true;
  text.after(preview);
  const counter=node('small','ws-count');
  const update=()=>{counter.textContent=(text.value.match(/\S+/g)||[]).length+tr(' words',' слов')};
  text.addEventListener('input',update);update();
  const hints={
    knowledge:tr('Explain how to do something. Start with the outcome…','Опишите, как выполнить задачу. Начните с результата…'),
    process:tr('Write each step on a new line…','Каждый шаг с новой строки…'),
    rule:tr('What rule should the team follow, and when?','Какое правило действует в команде и когда?')
  };
  const hint=()=>{text.placeholder=hints[form.elements.operation.value]};
  form.addEventListener('change',hint);hint();
  one('.doc-meta',form).prepend(avatar(rail.dataset.user));
  for(const b of all('[data-glyph]',form))b.replaceChildren(icon(b.dataset.glyph));
  for(const b of all('button[data-symbol]',form))b.prepend(icon(b.dataset.symbol));

  all('.types label',form).forEach(l=>l.prepend(icon(({knowledge:'FileText',process:'Workflow',rule:'ShieldCheck'})[one('input',l).value])));
  const previewButton=button(tr('Preview','Просмотр'),async()=>{
    if(!preview.hidden){text.hidden=false;preview.hidden=true;previewButton.textContent=tr('Preview','Просмотр');previewButton.prepend(icon('Eye'));text.focus();return}
    const fields=new FormData(form);fields.set('action','document_preview');
    previewButton.disabled=true;
    try{
      const response=await fetch(location.href,{method:'POST',body:fields});
      if(!response.ok||response.headers.get('x-document-preview')!=='1')throw Error();
      preview.innerHTML=await response.text();
      text.hidden=true;preview.hidden=false;previewButton.textContent=tr('Write','Редактор');
    }catch{previewButton.textContent=tr('Retry preview','Повторить просмотр')}
    finally{previewButton.disabled=false}
  },'ws-preview-button');
  one('.doc-meta',form).append(counter);
  previewButton.prepend(icon('Eye'));
  tools.append(previewButton);
  form.addEventListener('change',()=>{if(!preview.hidden)previewButton.click()});
  text.oninvalid=()=>{if(!preview.hidden)previewButton.click()};
}
if(section==='documents'){library();editor()}
function enhanceDrive(){
  const upload=one('form[data-drive]'), heading=one('.page-heading',main);
  if(!upload||!heading)return;
  const settings=one('.drive-settings');
  const hint=upload.nextElementSibling;
  const tools=node('div','ws-tools');
  heading.append(tools);
  if(settings){
    const show=button(tr('Storage','Хранилище'),()=>{
      const el=dialog(tr('Storage settings','Настройки хранилища'),settings);
      el.addEventListener('close',()=>settings.remove());
    });
    show.prepend(icon('Settings'));tools.append(show);settings.remove();
  }
  const tray=node('section','ws-upload');
  upload.before(tray);tray.append(upload);
  if(hint?.tagName==='SMALL')tray.append(hint);
  const showUpload=button(tr('Upload file','Загрузить файл'),()=>dialog(tr('Upload file','Загрузить файл'),tray),'button primary');
  showUpload.prepend(icon('Upload'));tools.append(showUpload);
  tray.remove();
  const file=one('[type=file]',upload);
  const drop=node('label','ws-drop');
  file.before(drop);
  drop.append(tile('Upload'),node('strong','',tr('Choose a file','Выберите файл')),file);
  upload.prepend(drop);
  const items=all('article.drive-file');
  const panel=node('section','ws-files');
  one('.drive-search')?.after(panel);
  const cats=new Set();
  for(const item of items){
    const path=one('strong',item),parts=path.textContent.split('/'),name=parts.pop();
    const ext=name.split('.').pop().toLowerCase();
    const i=/^(png|jpg|jpeg|webp|gif|avif)$/.test(ext)?1:/^(tsv|csv|xlsx?)$/.test(ext)?2:0;
    item.dataset.category=String(i);
    cats.add(i);
    path.replaceChildren(tile(['FileText','FileImage','FileSpreadsheet'][i],[4,2,1][i]),node('span','',name));
    path.lastElementChild.append(node('small','',parts.join(' / ')||'/'));
    for(const a of all('.drive-version > a:first-child',item))a.prepend(icon('Download'));
    for(const b of all('[data-copy-markdown]',item))b.prepend(icon('Link'));
    panel.append(item);
  }
  if(items.length){
    const filters=[[tr('All files','Все файлы')+'  '+items.length,()=>items.forEach(item=>item.hidden=false)]];
    [tr('Documents & other','Документы и прочее'),tr('Images','Изображения'),tr('Tables','Таблицы')].forEach((label,i)=>{
      if(cats.has(i))filters.push([label,()=>items.forEach(item=>item.hidden=Number(item.dataset.category)!==i)]);
    });
    tabs(filters,one('.drive-search')||panel);
  }else{
    panel.append(tile('FolderOpen'),node('h3','',query.get('q')||query.get('focus')?tr('No matching files','Ничего не найдено'):tr('Upload the first project file','Загрузите первый файл проекта')));
    panel.classList.add('ws-placeholder');
    if(panel.nextSibling?.nodeType===3)panel.nextSibling.remove();
  }
}
function connect(){
  const form=one('[data-connect]');
  if(!form)return;
  const clients=one('.clients',form);
  const title=one('h2',form.parentElement);
  title.textContent=tr('Choose your client','Выберите клиент');
  const clientButtons=node('div','clients ws-clients');
  const box=node('div','ws-setup');
  const info=form.previousElementSibling;
  const result=one('[data-instructions]');
  const error=one('[data-error]');
  form.before(clientButtons);
  box.append(info,form,error,result);
  clients.hidden=true;
  const expires=one('[name=expiration]',form), permanent=one('[name=permanent]',form);
  const helper=node('div','ws-tools');
  for(const days of [7,30,90]){
    helper.append(button(days+tr(' days',' дней'),()=>{
      if(permanent.checked)permanent.click();
      expires.value=new Date(Date.now()+days*86400000).toISOString().slice(0,10);
    },'ws-chip'));
  }
  form.before(helper);
  const submit=one('button',form);
  const pending=()=>{
    const modal=box.closest('dialog');
    if(modal)one('.ws-x',modal).disabled=submit.disabled;
    all('button',helper).forEach(b=>b.disabled=submit.disabled);
  };
  new MutationObserver(pending).observe(submit,{attributes:true,attributeFilter:['disabled']});
  all('.template-client',form).forEach((label,i)=>{
    const client=label.textContent.trim();
    const b=button('',()=>{
      for(const check of all('.key-options input[type=checkbox]',form))check.checked=check.defaultChecked;
      one('.key-options [value=write]',form)?.onchange();
      one('input',label).checked=true;
      const el=dialog(tr('Connect ','Подключить ')+client,box);
      el.oncancel=e=>{if(submit.disabled)e.preventDefault()};
      const sync=()=>{helper.hidden=form.hidden=info.hidden=!result.hidden};
      sync();
      const observer=new MutationObserver(sync);
      observer.observe(result,{attributes:true,attributeFilter:['hidden']});
      el.addEventListener('close',()=>{observer.disconnect();one('[data-hide-key]',box).click();error.hidden=true;box.remove()});
    },'ws-client');
    const text=node('span','',client);
    text.append(node('small','',i===3?tr('MCP URL and API key','Адрес MCP и ключ API'):tr('Configuration and API key','Конфигурация и ключ API')));
    b.append(tile(['Terminal','Asterisk','Box','Plug'][i],[1,0,2,4][i]),text,icon('ChevronRight'));
    clientButtons.append(b);
  });
  function bindPermissions(root){
    for(const group of all('.key-options:not([data-bound])',root)){
      group.dataset.bound='1';
      const write=one('[value=write]',group);
      const sync=()=>{
        for(const box of all('[value=attachment_add],[value=assign],[value=manage]',group)){
          box.disabled=!write.checked;
          if(box.disabled)box.checked=false;
        }
      };
      write.onchange=sync;
      sync();
    }
  }
  bindPermissions(form);
  const enhanceKeys=()=>all('form.ai-row:not(.ws-key)',main).forEach(f=>{
    bindPermissions(main);
    f.classList.add('ws-key');
    const login=one('[name=agent]',f).value;
    const client=login.split('-')[0];
    const label=one('span',f);
    label.prepend(node('strong','',({claude:'Claude Code',cursor:'Cursor',codex:'Codex'})[client]||tr('Other client','Другой клиент')));
    f.prepend(tile('Plug',1));
    one('button',f).onclick=e=>{
      e.preventDefault();
      const body=node('div','ws-setup');
      body.append(node('p','',login+' · '+tr('This key will stop working immediately.','Ключ сразу перестанет работать.')),button(e.currentTarget.textContent,()=>f.requestSubmit(one('button',f)),'button primary'));
      dialog(tr('Revoke access?','Отозвать доступ?'),body);
    };
  });
  enhanceKeys();
  new MutationObserver(enhanceKeys).observe(main,{childList:true});
}
function team(){
  const roster=one('.roster'), members=all('.member-row[data-match]',roster);
  const groups=[
    ['people',tr('Everyone','Все'),m=>m.dataset.role!=='agent'&&m.dataset.active==='1'],
    ['lead',tr('Leads','Руководители'),m=>m.dataset.role==='lead'&&m.dataset.active==='1'],
    ['worker',tr('Assignees','Исполнители'),m=>m.dataset.role==='worker'&&m.dataset.active==='1'],
    ['viewer',tr('Viewers','Наблюдатели'),m=>m.dataset.role==='viewer'&&m.dataset.active==='1'],
    ['agent',tr('AI clients','Клиенты ИИ'),m=>m.dataset.role==='agent'&&m.dataset.active==='1'],
    ['disabled',tr('Disabled','Отключены'),m=>m.dataset.active==='0']
  ].filter(([,label,test])=>members.some(test));
  members.forEach(m=>{
    const name=one('strong',m);
    name.prepend(avatar(name.textContent));
    const role=m.children[1];
    if(role.textContent.trim()){
      role.textContent=role.textContent.trim();
      role.classList.add('ws-status',({lead:'hue2',worker:'hue3',viewer:'hue4',agent:'hue1'})[m.dataset.role]||'hue4');
    }
    const last=m.lastElementChild;
    last.title=last.textContent;
    last.textContent=last.textContent.replace(/(codex|cursor|claude)-[0-9a-f]{20}/g,(_,s)=>({codex:'Codex',cursor:'Cursor',claude:'Claude Code'})[s]);
  });
  const find=one('input',roster);find.removeAttribute('data-filter');
  let filter=groups[0]?.[2];
  function apply(){
    for(const member of members){
      member.hidden=!filter(member)||!member.textContent.toLowerCase().includes(find.value.toLowerCase().trim());
    }
  }
  find.oninput=apply;
  if(groups.length>1)tabs(groups.map(([,label,test])=>[label,()=>{filter=test;apply()}]),roster);
  apply();
  const access=one('[data-page=team]');
  if(access){
    const a=node('a','button primary',tr('Invite teammate','Пригласить сотрудника'));
    a.href=access.href+'#invite';a.prepend(icon('UserPlus'));one('.page-heading').append(a);
  }
}
function access(){
  const [invites,agents]=all('.access-area');
  if(!invites)return;
  const title=one('.ws-intro');
  one('h1',title).textContent=tr('Organization settings','Настройки организации');
  const forms=one('.invitations',invites);
  const members=one('main>.office-grid');
  const create=one('main>form.office-form');
  const options=all('section',forms);
  const panel=node('div','ws-invite');
  panel.append(forms);
  const invitationTabs=tabs([tr('Personal invitation','Личное приглашение'),tr('Group link','Групповая ссылка')].map((label,i)=>[label,()=>{
    options.forEach((card,j)=>card.hidden=i!==j);
  }]),forms);
  one('button',invitationTabs).click();
  const add=button(tr('Invite teammate','Пригласить сотрудника'),()=>dialog(add.textContent,panel),'button primary');
  add.prepend(icon('UserPlus'));
  const line=node('div','page-heading');title.before(line);line.append(title,add);
  const requests=node('div','ws-requests');
  const req=all('.invite-row:has([value="approve"])',invites);
  if(req.length){requests.append(req[0].previousElementSibling,...req)}
  else requests.append(node('p','ws-placeholder',tr('No pending requests','Нет заявок на рассмотрение')));
  invites.before(requests);
  if(!invites.textContent.trim())invites.append(node('p','ws-placeholder',tr('No active invitations','Нет активных приглашений')));
  if(!agents.textContent.trim())agents.append(node('p','ws-placeholder',tr('Connect your AI to delegate permissions.','Подключите ИИ, чтобы делегировать права.')));
  const groups=[[members,create],[requests],[invites],[agents],[one('.org-people')]];
  const show=i=>groups.forEach((blocks,n)=>blocks.forEach(el=>el.hidden=i!==n));
  const active=one('.invite-result')?2:query.has('members')?4:0;
  tabs([tr('Projects','Проекты'),tr('Requests','Заявки')+'  '+req.length,tr('Invitations','Приглашения'),tr('AI permissions','Права ИИ'),tr('Members','Сотрудники')].map((s,i)=>[s,()=>show(i)]),requests,active);
  show(active);
  for(const f of all('form',members)){
    const label=one('label',f);
    label.prepend(avatar(label.textContent.trim()));
  }
  if(location.hash==='#invite'){history.replaceState(null,'',location.pathname+location.search);add.click()}
}
function profile(){
  const card=one('.login-card',main);
  if(!card)return;
  const user=rail.dataset.user;
  const box=node('section','ws-account');
  const lead=node('div','ws-identity');
  lead.append(avatar(user),node('h2','',user));
  box.append(lead);
  const company=one('.companies summary');
  const rows=[[tr('Company','Компания'),company?.textContent,e=>{e.stopPropagation();company?.click()}],[tr('Project','Проект'),one('#project').value,()=>{one('#project').focus();one('#project').showPicker?.()}]];
  for(const [label,value,fn] of rows){
    if(value){const b=button(label,fn,'ws-setting');b.append(node('span','',value),icon('ChevronRight'));box.append(b)}
  }
  const ai=one('[data-page=connect]');
  if(ai){const a=node('a','ws-setting',ai.textContent);a.href=ai.href;a.append(icon('ChevronRight'));box.append(a)}
  card.before(box);
  const change=button(one('h1',card).textContent,()=>dialog(tr('Change password','Изменить пароль'),card),'button secondary');
  const security=node('section','ws-account');
  const row=node('div','ws-security');
  row.append(node('h2','',tr('Account security','Безопасность аккаунта')),change);
  const logout=one('.profile form',rail).cloneNode(true);
  const leave=one('button',logout);
  leave.append(leave.title);
  security.append(row,logout);
  box.after(security);
  card.remove();
  if(one('[role=alert]',card))change.click();
}
function records(){
  const findings=section==='findings', review=section==='runs';
  const root=one(findings?'.desk-findings':review?'.desk-runs':'.question-list');
  if(!root||query.has('question')||query.has('task'))return;
  const create=one(':scope > details.sheet',root);
  if(create)one('.page-heading',main).append(create);
  const items=all(':scope > article.question,:scope > section.office-card',root);
  if(!items.length||findings&&!one('p',items[0])||review&&!items.some(item=>item.id))return;
  const split=node('div','ws-split'), list=node('nav','ws-records'), body=node('div','ws-record-body');
  items[0].before(split);
  split.append(list,body);
  const choices=items.map((item,i)=>{
    const subject=one(findings?'p':review?'h2':'.question-text',item);
    const meta=one(findings?'h2':review?'h3':'.people',item);
    const key=item.dataset.question||item.id||String(i);
    const choice=button('',()=>select(key),'ws-choice');
    choice.dataset.key=key;
    choice.append(node('small','',meta?.innerText.trim()||''),node('strong','',subject?.textContent.trim()));
    list.append(choice);
    body.append(item);
    return choice;
  });
  function select(key){
    root.closest('[data-live]')?.setAttribute('data-selected',key);
    choices.forEach((b,i)=>{
      items[i].hidden=b.dataset.key!==key;
      if(items[i].hidden)b.removeAttribute('aria-current');
      else b.setAttribute('aria-current','true');
    });
  }
  const last=root.closest('[data-live]')?.dataset.selected||location.hash.slice(1);
  select(choices.find(b=>b.dataset.key===last)?.dataset.key||choices[0].dataset.key);
  if(review)window.addEventListener('hashchange',()=>choices.find(b=>'#'+b.dataset.key===location.hash)?.click());
}
if(['findings','runs','questions','decisions'].includes(section)){
  records();
  const live=one('[data-live]');
  if(live)new MutationObserver(records).observe(live,{childList:true});
}
function providers(){
  const panels=all('section[data-tab]',main);
  if(panels.length>1){
    const show=index=>panels.forEach((panel,i)=>panel.hidden=i!==index);
    tabs(panels.map((panel,i)=>[panel.dataset.tab,()=>show(i)]),panels[0]);
    show(0);
  }
  const glyphs={search:'Search',classification:'Layers',files:'FileText',vision:'Eye',embeddings:'Network'};
  all('[data-operation]',main).forEach((row,i)=>{
    one('span',row).prepend(tile(glyphs[row.dataset.operation],i));
  });
}
if(section==='ai')providers();
if(section==='drive')enhanceDrive();
if(section==='connect')connect();
if(section==='summary')team();
if(section==='team')access();
if(section==='profile')profile();
if(section==='events'){
  const desk=one('.desk-events');
  for(const row of all('.event-row',desk)){
    const actor=one('strong',row);actor.prepend(avatar(actor.textContent));
    const date=one('small',row);
    const dt=new Date(date.textContent.trim().split(' · ')[0].trim());
    if(!isNaN(dt)){date.title=date.textContent;date.textContent=dt.toLocaleString(document.documentElement.lang,{dateStyle:'medium',timeStyle:'short'})}
  }
}
})();
