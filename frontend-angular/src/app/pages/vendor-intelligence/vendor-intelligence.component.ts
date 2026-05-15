import { Component, OnInit } from '@angular/core';
import { ActivatedRoute, Router } from '@angular/router';
import { GenealogyService } from '../../core/services/genealogy.service';
import { RawArticle, VendorClient } from '../../core/models/batch.model';

interface ArticleField {
  key: string;
  value: string;
}

@Component({
  selector: 'app-vendor-intelligence',
  templateUrl: './vendor-intelligence.component.html',
  styleUrls: ['./vendor-intelligence.component.scss']
})
export class VendorIntelligenceComponent implements OnInit {
  clients: VendorClient[] = [];
  filteredClients: VendorClient[] = [];
  selectedClient: VendorClient | null = null;

  articleRows: RawArticle[] = [];
  columns: string[] = [];
  activeRowIndex: number | null = null;
  activeEntries: ArticleField[] = [];

  clientSearch = '';
  clientsLoading = false;
  clientsError = '';
  detailsLoading = false;
  detailsError = '';

  private readonly preferredColumns = [
    'id',
    'clients',
    'title',
    'publisher',
    'source',
    'published',
    'published_at',
    'category',
    'relevance_score',
    'processing_status',
    'extraction_status',
    'summary',
    'key_facts',
    'snippet',
    'url',
    'source_url',
    'collected_at',
    'collection_run_id',
    'extraction_method',
    'extraction_reason',
    'fda_metadata',
    'alternative_sources',
    'duplicate_of',
    'url_hash',
    'extracted_text',
    'embedding',
    'search_vector'
  ];

  constructor(
    private route: ActivatedRoute,
    private router: Router,
    private svc: GenealogyService
  ) {}

  ngOnInit() {
    this.loadClients();
  }

  get totalArticleCount(): number {
    return this.clients.reduce((total, client) => total + client.article_count, 0);
  }

  get activeRow(): RawArticle | null {
    if (this.activeRowIndex === null) return null;
    return this.articleRows[this.activeRowIndex] ?? null;
  }

  loadClients() {
    this.clientsLoading = true;
    this.clientsError = '';

    this.svc.getVendorIntelligenceClients().subscribe({
      next: clients => {
        this.clients = clients;
        this.filteredClients = [...clients];
        this.clientsLoading = false;
        const requestedClient = this.route.snapshot.queryParamMap.get('vendor');
        if (requestedClient) this.selectClientByName(requestedClient);
      },
      error: () => {
        this.clientsLoading = false;
        this.clientsError = 'Could not load clients/vendors';
      }
    });
  }

  filterClients() {
    const query = this.clientSearch.trim().toLowerCase();
    this.filteredClients = query
      ? this.clients.filter(client => client.name.toLowerCase().includes(query))
      : [...this.clients];
  }

  selectClient(client: VendorClient) {
    if (this.selectedClient?.name === client.name && this.articleRows.length > 0) return;

    this.selectedClient = client;
    this.articleRows = [];
    this.columns = [];
    this.activeRowIndex = null;
    this.activeEntries = [];
    this.detailsLoading = true;
    this.detailsError = '';

    this.svc.getVendorIntelligenceDetails(client.name).subscribe({
      next: rows => {
        this.articleRows = rows;
        this.columns = this.buildColumns(rows);
        this.detailsLoading = false;
        if (rows.length > 0) this.selectRow(0);
      },
      error: () => {
        this.detailsLoading = false;
        this.detailsError = `Could not load details for ${client.name}`;
      }
    });
  }

  selectRow(index: number) {
    this.activeRowIndex = index;
    const row = this.articleRows[index];
    this.activeEntries = row
      ? this.columns.map(key => ({ key, value: this.formatValue(row[key]) }))
      : [];
  }

  selectClientByName(name: string) {
    const lowerName = name.trim().toLowerCase();
    const client = this.clients.find(item => item.name.toLowerCase() === lowerName);
    this.selectClient(client ?? { name, article_count: 0 });
  }

  goBack() {
    this.router.navigate(['/']);
  }

  clientInitials(name: string): string {
    return name
      .split(/\s+/)
      .filter(Boolean)
      .slice(0, 2)
      .map(part => part[0]?.toUpperCase() ?? '')
      .join('');
  }

  preview(value: unknown, maxLength = 140): string {
    const text = this.formatValue(value).replace(/\s+/g, ' ').trim();
    if (text.length <= maxLength) return text;
    return `${text.slice(0, maxLength - 3)}...`;
  }

  trackByClient(_index: number, client: VendorClient): string {
    return client.name;
  }

  trackByColumn(_index: number, column: string): string {
    return column;
  }

  trackByRow(index: number, row: RawArticle): string {
    return String(row.id ?? index);
  }

  trackByEntry(_index: number, entry: ArticleField): string {
    return entry.key;
  }

  private buildColumns(rows: RawArticle[]): string[] {
    const keys = new Set<string>();
    rows.forEach(row => Object.keys(row).forEach(key => keys.add(key)));

    const ordered = this.preferredColumns.filter(column => keys.has(column));
    const rest = [...keys]
      .filter(column => !this.preferredColumns.includes(column))
      .sort((left, right) => left.localeCompare(right));

    return [...ordered, ...rest];
  }

  private formatValue(value: unknown): string {
    if (value === null || value === undefined || value === '') return '-';
    if (Array.isArray(value)) return value.map(item => this.formatValue(item)).join(', ');
    if (typeof value === 'object') return JSON.stringify(value, null, 2);
    return String(value);
  }
}
