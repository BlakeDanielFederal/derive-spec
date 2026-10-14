import { Injectable } from '@angular/core';
import { HttpClient } from '@angular/common/http';
import { Observable } from 'rxjs';

export interface OrderSummary {
  count: number;
}

@Injectable({ providedIn: 'root' })
export class OrderService {
  constructor(private http: HttpClient) {}

  summary(): Observable<OrderSummary> {
    return this.http.get<OrderSummary>('/orderSummary.do');
  }

  isBusy(summary: OrderSummary): boolean {
    return summary.count > 500;
  }
}
