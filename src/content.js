import profileImage from '../images/profile-web.jpg';
import memtailorFigure from '../images/memtailor.png';

export const profile = {
  name: 'Senyang Su',
  role: "Master's Student",
  field: 'Computer Science',
  affiliation: 'Huazhong University of Science and Technology',
  location: 'Wuhan, China',
  introduction:
    'I am a master\'s student at Huazhong University of Science and Technology and a member of HUST Media Lab. My research focuses on interactive scene generation.',
  image: profileImage,
  imageAlt: 'Portrait of Senyang Su',
};

// Add a URL to make a contact entry appear in the hero.
export const contactLinks = [
  { id: 'email', label: 'Email', href: 'mailto:susenyang@hust.edu.cn' },
  { id: 'github', label: 'GitHub', href: 'https://github.com/Sy-SU' },
  {
    id: 'scholar',
    label: 'Scholar',
    href: 'https://scholar.google.com/citations?user=pOZe28MAAAAJ&hl=zh-CN',
  },
  {
    id: 'zhihu',
    label: 'Zhihu',
    href: 'https://www.zhihu.com/people/hong-lou-meng-zhong-57',
  },
  { id: 'bilibili', label: 'Bilibili', href: 'https://space.bilibili.com/85716322' },
  { id: 'cv', label: 'CV', href: null },
];

export const research = [
  {
    id: 'memtailor',
    title:
      'MemTailor: Hierarchical Memory-Augmented Multi-Expert Learning for Long-Tailed Recognition',
    venue: 'NeurIPS 2026 · Poster',
    authors: [
      {
        name: 'Yuyang Sun',
        href: 'https://openreview.net/profile?id=~Yuyang_Sun4',
        equalContribution: true,
      },
      {
        name: 'Senyang Su',
        href: 'https://openreview.net/profile?id=~Senyang_Su1',
        equalContribution: true,
        highlight: true,
      },
      {
        name: 'Xiaotian Wang',
        href: 'https://openreview.net/profile?id=~Xiaotian_Wang7',
      },
      {
        name: 'Pengkun Wang',
        href: 'https://openreview.net/profile?id=~Pengkun_Wang1',
        corresponding: true,
      },
      {
        name: 'Yang Wang',
        href: 'https://openreview.net/profile?id=~Yang_Wang32',
        corresponding: true,
      },
    ],
    summary:
      'MemTailor gives each expert a hierarchical memory with more space for rare classes. The experts use stored visual features to augment training examples and refine uncertain predictions at test time.',
    image: memtailorFigure,
    imageAlt: 'MemTailor architecture with three experts, class-aware memory and multi-scale prediction fusion',
    figureCaption: 'Figure 1. MemTailor overview',
    license: { label: 'CC BY 4.0', href: 'https://creativecommons.org/licenses/by/4.0/' },
    links: [
      { label: 'OpenReview', href: 'https://openreview.net/forum?id=M3ibqP4C54' },
      { label: 'PDF', href: 'https://openreview.net/pdf?id=M3ibqP4C54' },
      { label: 'NeurIPS', href: 'https://neurips.cc/virtual/2026/poster/153342' },
    ],
  },
];

export const education = [
  {
    id: 'hust-masters',
    degree: "Master's degree",
    status: 'In progress',
    field: 'Computer Science',
    institution: 'Huazhong University of Science and Technology',
    dates: '2026-Present',
    location: 'Wuhan, China',
  },
  {
    id: 'hzau-bachelors',
    degree: "Bachelor's degree",
    status: null,
    field: 'Information and Computing Science',
    institution: 'Huazhong Agricultural University',
    dates: '2022-2026',
    location: 'Wuhan, China',
  },
];

export const awards = [
  {
    name: 'CCPC National Invitational Contest',
    detail: 'Gold Award',
    context: 'Guizhou (2026)',
  },
  {
    name: 'ICPC Asia Regional Contests',
    detail: 'Bronze Medals',
    context: '50th Nanjing Regional (2025) / 49th Shenyang Regional (2024)',
  },
  {
    name: 'Group Programming Ladder Tournament',
    detail: 'Second Prize',
    context: 'National Final (2025)',
  },
];

export const projects = [
  {
    name: '3D Shape Tokenization',
    subtitle: 'Latent Flow Matching Reproduction',
    description:
      'An open-source reproduction of 3D Shape Tokenization via Latent Flow Matching, with reproducible training, evaluation, and reconstruction visualizations.',
    websiteUrl: 'https://sy-su.github.io/3D-Shape-Tokenization/',
    codeUrl: 'https://github.com/Sy-SU/3D-Shape-Tokenization',
  },
  {
    name: 'VAE vs GAN',
    subtitle: 'Generative Models Reading Report',
    description:
      'A comparative reading report on Gaussian mixture models, VAEs, GANs, and diffusion models, with a controlled VAE–DCGAN experiment on MNIST.',
    websiteUrl: 'https://sy-su.github.io/VAEvsGAN/',
    codeUrl: 'https://github.com/Sy-SU/VAEvsGAN',
  },
];
