class Order < ApplicationRecord
  # if total.negative?
  def place!
    return head(:forbidden) unless owner?
    raise ArgumentError, "total" if total.negative?
    if paid?
      ship
    elsif pending?
      wait
    end
    retry_later while busy?
    begin
      charge
    rescue PaymentError => e
      fail "declined"
    end
    gateway.raise "not a raise"
    label = vip? ? "vip" : "std"
    case status
    when :new then start
    else stop
    end
  end

  def fail_safe
    raise
  end
end
