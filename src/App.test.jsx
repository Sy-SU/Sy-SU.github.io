import { statSync } from 'node:fs';
import { fireEvent, render, screen, within } from '@testing-library/react';
import { describe, expect, it } from 'vitest';
import { App } from './App';

describe('personal homepage', () => {
  it('renders the public profile and background content', () => {
    render(<App />);

    expect(screen.getByRole('heading', { level: 1, name: 'Senyang Su' })).toBeVisible();
    expect(screen.getByRole('img', { name: 'Portrait of Senyang Su' })).toBeVisible();
    expect(screen.queryByText('苏森阳')).not.toBeInTheDocument();
    expect(screen.getByText(/Master['’]s Student/, { selector: '.role' })).toBeVisible();
    expect(screen.getByRole('heading', { name: 'Background' })).toBeVisible();
    expect(screen.getByText('Information and Computing Science')).toBeVisible();
    expect(screen.getByText('Gold Award')).toBeVisible();
  });

  it('renders public contact links and hides empty interfaces', () => {
    render(<App />);

    expect(screen.getByRole('link', { name: 'Email' })).toHaveAttribute(
      'href',
      'mailto:susenyang@hust.edu.cn',
    );
    expect(
      screen
        .getAllByRole('link', { name: 'GitHub' })
        .find(link => link.getAttribute('href') === 'https://github.com/Sy-SU'),
    ).toBeDefined();
    expect(screen.getByRole('link', { name: 'Zhihu' })).toHaveAttribute(
      'href',
      'https://www.zhihu.com/people/hong-lou-meng-zhong-57',
    );
    expect(screen.getByRole('link', { name: 'Bilibili' })).toHaveAttribute(
      'href',
      'https://space.bilibili.com/85716322',
    );
    const scholar = screen.getByRole('link', { name: 'Scholar' });
    expect(scholar).toBeVisible();
    expect(scholar).toHaveAttribute(
      'href',
      'https://scholar.google.com/citations?user=pOZe28MAAAAJ&hl=zh-CN',
    );
    expect(scholar).toHaveAttribute('target', '_blank');
    expect(screen.queryByRole('link', { name: 'CV' })).not.toBeInTheDocument();
  });

  it('shows MemTailor with the published author order, credits and official links', () => {
    render(<App />);

    const section = screen.getByRole('region', { name: 'Publications' });
    expect(screen.getByRole('link', { name: 'Publications' })).toHaveAttribute(
      'href', '#' + section.id,
    );
    const paper = within(within(section).getByRole('article', { name: /^MemTailor:/ }));
    expect(paper.getByText('NeurIPS 2026 · Poster')).toBeVisible();
    expect(paper.getByText('Senyang Su', { selector: 'strong' })).toBeVisible();
    const authors = paper.getAllByRole('link').filter(link => link.href.includes('/profile?id='));
    expect(authors.map(link => link.textContent)).toEqual([
      'Yuyang Sun†', 'Senyang Su†', 'Xiaotian Wang', 'Pengkun Wang*', 'Yang Wang*',
    ]);
    expect(paper.getByText('† Equal contribution · * Corresponding authors')).toBeVisible();
    expect(paper.getByRole('img', { name: /MemTailor architecture/ })).toBeVisible();
    expect(paper.getByRole('link', { name: 'OpenReview' })).toHaveAttribute(
      'href', 'https://openreview.net/forum?id=M3ibqP4C54',
    );
    const pdf = paper.getByRole('link', { name: 'PDF' });
    expect(pdf).toHaveAttribute('href', '/papers/MemTailor.pdf');
    expect(statSync('public' + pdf.pathname).isFile()).toBe(true);
    expect(paper.getByRole('link', { name: 'NeurIPS' })).toHaveAttribute(
      'href', 'https://neurips.cc/virtual/2026/poster/153342',
    );
  });

  it('renders the selected project with verified destinations', () => {
    render(<App />);

    expect(screen.getByRole('heading', { name: 'Projects' })).toBeVisible();
    expect(screen.getByText('VAE vs GAN', { selector: 'h3' })).toBeVisible();
    expect(
      screen.getAllByRole('link', { name: /Project website/ }).find(
        link => link.getAttribute('href') === 'https://sy-su.github.io/VAEvsGAN/',
      ),
    ).toBeDefined();
    expect(
      screen
        .getAllByRole('link', { name: 'GitHub' })
        .find(link => link.getAttribute('href') === 'https://github.com/Sy-SU/VAEvsGAN'),
    ).toBeDefined();
    expect(screen.getByText('3D Shape Tokenization', { selector: 'h3' })).toBeVisible();
    expect(
      screen.getAllByRole('link', { name: /Project website/ }).find(
        link =>
          link.getAttribute('href') === 'https://sy-su.github.io/3D-Shape-Tokenization/',
      ),
    ).toBeDefined();
    expect(
      screen
        .getAllByRole('link', { name: 'GitHub' })
        .find(
          link =>
            link.getAttribute('href') ===
            'https://github.com/Sy-SU/3D-Shape-Tokenization',
        ),
    ).toBeDefined();
  });

  it('opens the compact navigation and closes it with Escape', () => {
    render(<App />);

    const openButton = screen.getByRole('button', { name: 'Open navigation' });
    const navigation = screen.getByRole('navigation', { name: 'Main navigation' });

    fireEvent.click(openButton);
    expect(screen.getByRole('button', { name: 'Close navigation' })).toHaveAttribute(
      'aria-expanded',
      'true',
    );
    expect(navigation).toHaveClass('is-open');

    fireEvent.keyDown(window, { key: 'Escape' });
    expect(screen.getByRole('button', { name: 'Open navigation' })).toHaveAttribute(
      'aria-expanded',
      'false',
    );
    expect(navigation).not.toHaveClass('is-open');
  });
});
